# app/main.py
"""Aplicación FastAPI del servicio de IA (T-204).

Al arrancar, el lifespan carga en segundo plano:
  1. compendios de actividad (CSV, instantáneo)
  2. métricas del test (test_metrics.json) para el rango ±%MAE
  3. modelo de visión: descarga y verifica best.pt, y lo carga (puede tardar decenas de segundos)
/health responde desde el primer momento; /ready responde 503 hasta que los tres están listos.

Se arranca con: uvicorn app.main:create_app --factory
"""

import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI

from . import salud
from .actividad import compendio as compendio_actividad
from .actividad.router import router as actividad_router
from .asistente.router import router as asistente_router
from .config import Settings, get_settings
from .errores import registrar_manejadores
from .estado import Estado
from .limite import LimiteTamano
from .observabilidad import MetricasServicio, MiddlewareObservabilidad, configurar_logs
from .observabilidad import router as metricas_router
from .texto.router import router as texto_router
from .vision.rango import Metricas
from .vision.router import router as vision_router

configurar_logs()
log = logging.getLogger("ia")


# transformers falla («cannot import name ...») si dos hilos lo importan a la vez. El modelo de calorías, el filtro y el
# LLM local se cargan en hilos distintos, así que se cargan de uno en uno.
_CARGA_TRANSFORMERS = threading.Lock()


def _en_serie(fabrica):
    def _cargar():
        with _CARGA_TRANSFORMERS:
            return fabrica()

    return _cargar


def _fabrica_vision(settings: Settings):
    if settings.modelo == "falso":
        from .vision.estimador import EstimadorFalso

        return EstimadorFalso
    from .vision.estimador import EstimadorSiglip
    from .vision.pesos import asegurar_pesos

    def _cargar():
        ruta = asegurar_pesos(settings.modelo_dir, settings.modelo_archivo, settings.modelo_sha256, settings.modelo_url)
        return EstimadorSiglip.desde_checkpoint(ruta, settings.dispositivo, settings.modelo_sha256 or "")

    return _en_serie(_cargar)


def _fabrica_filtro(settings: Settings):
    from .vision.filtro import FiltroSiglip

    return _en_serie(lambda: FiltroSiglip.cargar(settings.filtro_comida_modelo, settings.dispositivo))


def _fabrica_llm(settings: Settings):
    from .llm import LLMFalso, LLMOpenAI, LLMTransformers

    if settings.llm == "openai":
        return lambda: LLMOpenAI(
            settings.llm_url,
            settings.llm_modelo,
            settings.llm_api_key,
            settings.llm_timeout_s,
            razonamiento=settings.llm_razonamiento,
        )
    if settings.llm == "transformers":
        return _en_serie(lambda: LLMTransformers(settings.llm_modelo, settings.dispositivo))
    return LLMFalso


def _fabrica_usda(settings: Settings):
    from .texto.usda import CacheUSDA, ClienteUSDA, USDADesactivado

    if not settings.usda_api_key:
        log.warning("IA_USDA_API_KEY vacío: sin respaldo en USDA, solo se usará la BAM")
        return USDADesactivado
    return lambda: ClienteUSDA(settings.usda_api_key, CacheUSDA(settings.usda_cache_path, settings.usda_cache_dias))


def cargar_componentes(estado: Estado, settings: Settings, en_segundo_plano: bool = True) -> None:
    from .texto import bam

    estado.cargar("compendios", lambda: compendio_actividad.cargar(settings.compendios_dir), en_segundo_plano=False)
    estado.cargar("metricas", lambda: Metricas.desde_archivo(settings.metricas_path), en_segundo_plano=False)
    estado.cargar("bam", lambda: bam.cargar(settings.bam_path, settings.bam_columnas), en_segundo_plano=False)
    estado.cargar("usda", _fabrica_usda(settings), en_segundo_plano=False)
    estado.cargar("vision", _fabrica_vision(settings), en_segundo_plano=en_segundo_plano)
    if settings.filtro_comida == "siglip":
        estado.cargar("filtro", _fabrica_filtro(settings), en_segundo_plano=en_segundo_plano)
    estado.cargar("llm", _fabrica_llm(settings), en_segundo_plano=en_segundo_plano)


def create_app(settings: Settings | None = None, cargar: bool = True) -> FastAPI:
    settings = settings or get_settings()
    if not settings.api_keys:
        log.warning("IA_API_KEYS está vacío: todas las rutas /v1/* responderán 401")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if cargar:
            cargar_componentes(app.state.estado, settings)
        yield

    app = FastAPI(
        title="Panda · Servicio de IA",
        version="0.2.0",
        lifespan=lifespan,
        description="Nutrientes por foto o por texto, minutos de actividad y asistente. Solo para el backend.",
    )
    app.state.estado = Estado()
    app.dependency_overrides[get_settings] = lambda: settings
    app.state.metricas = MetricasServicio()
    app.add_middleware(LimiteTamano, max_bytes=settings.max_bytes + settings.margen_multipart)
    app.add_middleware(MiddlewareObservabilidad, metricas=app.state.metricas)  # la más externa: ve también los 413
    registrar_manejadores(app)
    app.include_router(salud.router)
    app.include_router(metricas_router)
    app.include_router(vision_router)
    app.include_router(actividad_router)
    app.include_router(texto_router)
    app.include_router(asistente_router)
    if settings.demo:
        from .demo import router as demo_router

        app.include_router(demo_router)
    return app
