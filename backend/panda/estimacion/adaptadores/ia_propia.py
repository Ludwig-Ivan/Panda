"""Adaptador real de visión: llama al servicio de IA propio (HU-74 · SCRUM-637).

- POST {IA_SERVICE_URL}/v1/vision/estimar con la imagen ya re-codificada (WebP sin EXIF: RI-S-09), header X-API-Key
  y timeout de 10 s como máximo.
- Timeout, errores de red, 429 y 5xx → ErrorVisionTransitorio (ProveedorResiliente decide si reintenta).
  JSON inválido, 401/403 y el resto de 4xx → ErrorVisionPermanente.
- No guarda la imagen ni escribe en la BD.

Formato de respuesta (SCRUM-768, opción A sin cambiar el contrato): el modelo devuelve totales del platillo, no una
lista de alimentos. Se entregan como UN AlimentoDetectado «Platillo (estimado por foto)» con gramos = masa estimada y
kcal_100g_estimada = kcal ÷ masa × 100, el campo que el contrato ya prevé para alimentos fuera del catálogo. Así la
comida queda con fuente_kcal = estimado_ia y requiere_revision = true, y el usuario puede corregirla.
La confianza se toma como 1 − %MAE de calorías del test oficial (0.83 con el modelo actual).

Nota: el criterio de HU-74 pide httpx.AsyncClient, pero el backend es Django síncrono (gunicorn gthread) y el
contrato VisionProvider.identificar es síncrono. Se usa un httpx.Client compartido (mismo pool de conexiones).
"""

import threading
from typing import Any

import httpx
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from panda.estimacion.puertos import (
    AlimentoDetectado,
    ErrorVisionPermanente,
    ErrorVisionTransitorio,
    ResultadoVision,
)

NOMBRE_PLATILLO = "Platillo (estimado por foto)"
TIMEOUT_MAX_S = 10.0
GRAMOS_MIN, GRAMOS_MAX = 1.0, 2000.0  # ck_comida_items_porcion
KCAL_100G_MAX = 900.0  # ck_alimentos_kcal: ningún alimento real supera ~900 kcal/100 g (aceite puro)

_cliente: httpx.Client | None = None
_lock = threading.Lock()


def cliente_compartido() -> httpx.Client:
    """Un solo cliente por proceso: reutiliza conexiones con el servicio de IA."""
    global _cliente
    with _lock:
        if _cliente is None:
            _cliente = httpx.Client(timeout=TIMEOUT_MAX_S)
        return _cliente


def _numero(datos: Any, *ruta: str) -> float:
    for clave in ruta:
        if not isinstance(datos, dict) or clave not in datos:
            raise ErrorVisionPermanente(f"Respuesta del servicio de IA sin {'.'.join(ruta)}")
        datos = datos[clave]
    if isinstance(datos, bool) or not isinstance(datos, int | float) or datos < 0:
        raise ErrorVisionPermanente(f"Valor inválido en {'.'.join(ruta)}")
    return float(datos)


def _codigo_error(r: httpx.Response) -> str | None:
    """Código de `{"error": {"code": ...}}` o None si el cuerpo no tiene ese formato."""
    try:
        datos = r.json()
    except ValueError:
        return None
    error = datos.get("error") if isinstance(datos, dict) else None
    codigo = error.get("code") if isinstance(error, dict) else None
    return codigo if isinstance(codigo, str) else None


def _a_resultado(datos: Any) -> ResultadoVision:
    kcal = _numero(datos, "nutrientes", "calorias", "valor")
    masa = _numero(datos, "nutrientes", "masa", "valor")
    pct_mae = _numero(datos, "nutrientes", "calorias", "pct_mae")
    modelo = datos.get("modelo") if isinstance(datos.get("modelo"), dict) else {}
    version = f"{modelo.get('nombre', 'desconocido')}@{modelo.get('version', '')}"[:80]
    if masa < GRAMOS_MIN:  # el modelo no ve comida en la foto
        return ResultadoVision(es_comida=False, proveedor=IAPropiaVisionProvider.nombre, modelo_version=version)
    alimento = AlimentoDetectado(
        nombre=NOMBRE_PLATILLO,
        gramos=round(min(masa, GRAMOS_MAX), 1),
        confianza=round(min(max(1 - pct_mae / 100, 0.0), 1.0), 2),
        kcal_100g_estimada=round(min(kcal / masa * 100, KCAL_100G_MAX), 2),
    )
    return ResultadoVision(
        es_comida=True, alimentos=[alimento], proveedor=IAPropiaVisionProvider.nombre, modelo_version=version
    )


class IAPropiaVisionProvider:
    nombre = "ia_propia"

    def __init__(self, url: str | None = None, api_key: str | None = None, cliente: httpx.Client | None = None):
        cfg = settings.PANDA["VISION"]
        self.url = (url or cfg["IA_SERVICE_URL"] or "").rstrip("/")
        self.api_key = api_key or cfg["API_KEY"]
        if not self.url or not self.api_key:
            raise ImproperlyConfigured("VISION_PROVIDER=ia_propia necesita IA_SERVICE_URL y VISION_API_KEY")
        self.cliente = cliente or cliente_compartido()

    def identificar(self, imagen_webp: bytes, timeout_s: float) -> ResultadoVision:
        if timeout_s <= 0:
            raise ErrorVisionTransitorio("Sin presupuesto de tiempo")
        try:
            r = self.cliente.post(
                f"{self.url}/v1/vision/estimar",
                files={"foto": ("foto.webp", imagen_webp, "image/webp")},
                headers={"X-API-Key": self.api_key},
                timeout=min(timeout_s, TIMEOUT_MAX_S),
            )
        except httpx.TransportError as exc:  # incluye TimeoutException y errores de conexión
            raise ErrorVisionTransitorio(type(exc).__name__) from exc
        if r.status_code == 429 or r.status_code >= 500:
            raise ErrorVisionTransitorio(f"Servicio de IA respondió {r.status_code}")
        if r.status_code == 422 and _codigo_error(r) == "NO_FOOD_DETECTED":
            # Respuesta válida del filtro «¿es comida?»: no es una falla del servicio ni abre el circuito.
            return ResultadoVision(es_comida=False, proveedor=self.nombre, modelo_version="filtro-comida")
        if r.status_code != 200:
            raise ErrorVisionPermanente(f"Servicio de IA respondió {r.status_code}")
        try:
            datos = r.json()
        except ValueError as exc:
            raise ErrorVisionPermanente("Respuesta del servicio de IA no es JSON") from exc
        if not isinstance(datos, dict):
            raise ErrorVisionPermanente("Respuesta del servicio de IA no es un objeto")
        return _a_resultado(datos)
