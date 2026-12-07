"""Logs estructurados sin datos personales y métricas para alertas (T-228, HU-87).

Logs:
- Una línea JSON por evento (LOG_FORMATO=json, el valor por defecto en Docker) o texto legible en desarrollo.
- Por petición se registra: método, PLANTILLA de la ruta (sin query string ni ids), status, duración y request id.
  Nunca cuerpos, imágenes, descripciones, mensajes del asistente, parámetros ni headers (la X-API-Key tampoco).
- El access log de uvicorn se desactiva (--no-access-log) porque imprime la query string (por ejemplo ?edad=).

Métricas (Prometheus, GET /metrics, solo dentro de la red privada):
- ia_peticiones_total{metodo, ruta, status}
- ia_latencia_segundos{ruta}  (histograma; de aquí sale la p95)
- ia_listo  (1 si /ready responde 200)
Las reglas de alerta están en deploy/prometheus/alertas.yml.
"""

import json
import logging
import os
import time
import uuid

from fastapi import APIRouter, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Gauge, Histogram, generate_latest
from starlette.types import ASGIApp, Message, Receive, Scope, Send

CAMPOS_EXTRA = ("request_id", "metodo", "ruta", "status", "duracion_ms", "componente")
BUCKETS = (0.05, 0.1, 0.25, 0.5, 1, 2, 3, 5, 8, 10, 15, 30, 60)


class FormatoJSON(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        datos = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S") + f".{int(record.msecs):03d}Z",
            "nivel": record.levelname,
            "logger": record.name,
            "mensaje": record.getMessage(),
        }
        datos |= {c: getattr(record, c) for c in CAMPOS_EXTRA if hasattr(record, c)}
        if record.exc_info:
            datos["error"] = record.exc_info[0].__name__ if record.exc_info[0] else "Exception"
        return json.dumps(datos, ensure_ascii=False)


def configurar_logs() -> None:
    nivel = os.getenv("LOG_LEVEL", "INFO")
    manejador = logging.StreamHandler()
    if os.getenv("LOG_FORMATO", "texto") == "json":
        formato = FormatoJSON()
        formato.converter = time.gmtime
        manejador.setFormatter(formato)
    else:
        manejador.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    raiz = logging.getLogger()
    raiz.handlers = [manejador]
    raiz.setLevel(nivel)
    for nombre in ("httpx", "httpx2"):  # registran URLs completas en INFO
        logging.getLogger(nombre).setLevel(logging.WARNING)
    logging.getLogger("uvicorn.access").disabled = True


class MetricasServicio:
    def __init__(self) -> None:
        self.registro = CollectorRegistry()
        self.peticiones = Counter(
            "ia_peticiones_total", "Peticiones atendidas", ["metodo", "ruta", "status"], registry=self.registro
        )
        self.latencia = Histogram(
            "ia_latencia_segundos", "Duración de las peticiones", ["ruta"], buckets=BUCKETS, registry=self.registro
        )
        self.listo = Gauge("ia_listo", "1 si todos los componentes están cargados", registry=self.registro)


log_peticiones = logging.getLogger("ia.peticiones")
RUTAS_SIN_LOG = {"/health", "/ready", "/metrics"}  # las consulta la plataforma cada pocos segundos


class MiddlewareObservabilidad:
    def __init__(self, app: ASGIApp, metricas: MetricasServicio):
        self.app, self.metricas = app, metricas

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        cabeceras = dict(scope.get("headers") or [])
        recibido = cabeceras.get(b"x-request-id", b"").decode("latin-1")[:64]
        request_id = recibido if recibido.replace("-", "").isalnum() else uuid.uuid4().hex[:16]
        estado = {"status": 500}
        inicio = time.perf_counter()

        async def enviar(mensaje: Message) -> None:
            if mensaje["type"] == "http.response.start":
                estado["status"] = mensaje["status"]
                mensaje.setdefault("headers", [])
                mensaje["headers"] = [*mensaje["headers"], (b"x-request-id", request_id.encode())]
            await send(mensaje)

        try:
            await self.app(scope, receive, enviar)
        finally:
            duracion = time.perf_counter() - inicio
            ruta_obj = scope.get("route")
            ruta = getattr(ruta_obj, "path", None) or "sin_ruta"  # 404: nunca la ruta cruda (cardinalidad y datos)
            status = estado["status"]
            self.metricas.peticiones.labels(scope["method"], ruta, str(status)).inc()
            self.metricas.latencia.labels(ruta).observe(duracion)
            if ruta not in RUTAS_SIN_LOG:
                log_peticiones.info(
                    "peticion",
                    extra={
                        "request_id": request_id,
                        "metodo": scope["method"],
                        "ruta": ruta,
                        "status": status,
                        "duracion_ms": round(duracion * 1000),
                    },
                )


router = APIRouter(tags=["Salud"])


@router.get("/metrics", include_in_schema=False)
def metrics(request: Request) -> Response:
    metricas: MetricasServicio = request.app.state.metricas
    metricas.listo.set(1 if request.app.state.estado.listo else 0)
    return Response(generate_latest(metricas.registro), media_type=CONTENT_TYPE_LATEST)
