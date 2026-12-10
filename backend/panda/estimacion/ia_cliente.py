"""Cliente del servicio de IA para texto, actividad y asistente (HU-86 · SCRUM-739, HU-63).

Errores:
- Transitorios (timeout, red, 429, 5xx): un reintento; si vuelve a fallar → 503 AI_UNAVAILABLE.
- Los 422 del servicio con un mensaje para el usuario (TEXT_NOT_UNDERSTOOD, FOOD_NOT_FOUND) se reenvían tal cual.
- Permanentes (401, 413, 415, otros 4xx, JSON inválido): no se reintentan → 502 AI_BAD_RESPONSE y se registra
  (son errores de configuración o de contrato, no del usuario).

Como en el adaptador de visión, el backend es síncrono: httpx.Client compartido en lugar de AsyncClient.
Nunca se registran textos, mensajes ni datos del perfil (RNF-SG-11).
"""

import threading
from typing import Any

import httpx
import structlog
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from panda.comun.errores import ErrorPanda

log = structlog.get_logger(__name__)

TIMEOUT_TEXTO_S = 30.0  # una extracción + hasta dos elecciones por ingrediente con Qwen
TIMEOUT_ASISTENTE_S = 600.0
TIMEOUT_ACTIVIDAD_S = 5.0
CODIGOS_PARA_USUARIO = {"TEXT_NOT_UNDERSTOOD", "FOOD_NOT_FOUND"}


class ServicioIANoDisponible(ErrorPanda):
    status_code, codigo = 503, "AI_UNAVAILABLE"
    mensaje = "El análisis no está disponible en este momento. Intenta de nuevo en unos minutos."


class RespuestaIAInvalida(ErrorPanda):
    status_code, codigo = 502, "AI_BAD_RESPONSE"
    mensaje = "No pudimos procesar la respuesta del análisis. Intenta de nuevo más tarde."


class ErrorReenviado(ErrorPanda):
    """Error del servicio de IA que ya trae un mensaje apto para el usuario: se reenvía con su código."""

    def __init__(self, codigo: str, mensaje: str | None, status_code: int, details: list | None = None):
        self.codigo = codigo
        super().__init__(mensaje, details=details, status_code=status_code)


class _Transitorio(Exception):
    def __init__(self, motivo: str, por_timeout: bool = False):
        super().__init__(motivo)
        self.por_timeout = por_timeout


_cliente: httpx.Client | None = None
_lock = threading.Lock()


def cliente_compartido() -> httpx.Client:
    global _cliente
    with _lock:
        if _cliente is None:
            _cliente = httpx.Client(timeout=TIMEOUT_TEXTO_S)
        return _cliente


class ClienteIA:
    def __init__(self, url: str | None = None, api_key: str | None = None, cliente: httpx.Client | None = None):
        cfg = settings.PANDA["VISION"]
        self.url = (url or cfg["IA_SERVICE_URL"] or "").rstrip("/")
        self.api_key = api_key or cfg["API_KEY"]
        if not self.url or not self.api_key:
            raise ImproperlyConfigured("El servicio de IA necesita IA_SERVICE_URL y VISION_API_KEY")
        self.cliente = cliente or cliente_compartido()

    # --- API pública
    def estimar_texto(self, texto: str) -> dict[str, Any]:
        # Sin reintento por timeout (T-264): repetir una extracción de ~30 s ocupa el hilo de
        # gunicorn 60 s y duplica
        # la carga del LLM. Errores de conexión, 429 y 5xx sí se reintentan una vez.
        return self._llamar(
            "POST", "/v1/texto/estimar", TIMEOUT_TEXTO_S, reintentar_timeout=False, json={"texto": texto}
        )

    def catalogo_actividad(self, edad: int, categoria: str | None = None) -> dict[str, Any]:
        params: dict[str, Any] = {"edad": edad}
        if categoria:
            params["categoria"] = categoria
        return self._llamar("GET", "/v1/actividad/catalogo", TIMEOUT_ACTIVIDAD_S, params=params)

    def calcular_actividad(self, **datos: Any) -> dict[str, Any]:
        return self._llamar("POST", "/v1/actividad/calcular", TIMEOUT_ACTIVIDAD_S, json=datos)

    def responder_asistente(self, datos: dict[str, Any]) -> dict[str, Any]:
        return self._llamar(
            "POST", "/v1/asistente/responder", TIMEOUT_ASISTENTE_S, reintentar_timeout=False, json=datos
        )

    # --- Interno -----------------------------------------------------------------------------------------------
    def _llamar(
        self, metodo: str, ruta: str, timeout_s: float, reintentar_timeout: bool = True, **kwargs: Any
    ) -> dict[str, Any]:
        for intento in range(2):
            try:
                return self._una_vez(metodo, ruta, timeout_s, **kwargs)
            except _Transitorio as exc:
                log.warning("servicio_ia_transitorio", ruta=ruta, intento=intento + 1, motivo=str(exc))
                if exc.por_timeout and not reintentar_timeout:
                    break
        raise ServicioIANoDisponible()

    def _una_vez(self, metodo: str, ruta: str, timeout_s: float, **kwargs: Any) -> dict[str, Any]:
        try:
            r = self.cliente.request(
                metodo, f"{self.url}{ruta}", headers={"X-API-Key": self.api_key}, timeout=timeout_s, **kwargs
            )
        except httpx.TransportError as exc:
            raise _Transitorio(type(exc).__name__, por_timeout=isinstance(exc, httpx.TimeoutException)) from exc
        if r.status_code == 429 or r.status_code >= 500:
            raise _Transitorio(f"HTTP {r.status_code}")
        try:
            datos = r.json()
        except ValueError as exc:
            log.error("servicio_ia_json_invalido", ruta=ruta, status=r.status_code)
            raise RespuestaIAInvalida() from exc
        if r.status_code == 200 and isinstance(datos, dict):
            return datos
        error = datos.get("error", {}) if isinstance(datos, dict) else {}
        if r.status_code == 422 and error.get("code") in CODIGOS_PARA_USUARIO:
            raise ErrorReenviado(error["code"], error.get("message"), 422, error.get("details") or [])
        if r.status_code == 404 and error.get("code") == "NOT_FOUND":
            raise ErrorReenviado("NOT_FOUND", error.get("message"), 404)
        log.error("servicio_ia_respuesta_inesperada", ruta=ruta, status=r.status_code, code=error.get("code"))
        raise RespuestaIAInvalida()
