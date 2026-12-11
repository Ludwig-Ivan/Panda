"""/health (proceso vivo) y /ready (modelos cargados). Sin autenticación: los usa la plataforma (T-204)."""

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

router = APIRouter(tags=["Salud"])


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.get("/ready", responses={503: {"description": "Algún modelo sigue cargando o falló"}})
def ready(request: Request) -> JSONResponse:
    estado = request.app.state.estado
    cuerpo = {
        "status": "ok" if estado.listo else "no_listo",
        "componentes": estado.resumen(),
        "fuentes_texto": _fuentes_texto(estado),
        "modelo_lenguaje": _modelo_lenguaje(estado),
    }
    return JSONResponse(cuerpo, status_code=200 if estado.listo else 503)


def _fuentes_texto(estado) -> dict:
    """Informa (sin bloquear /ready) si el texto podrá encontrar alimentos: BAM con N filas y USDA activo o no."""
    from .texto.usda import USDADesactivado

    bam, usda = estado.obtener("bam"), estado.obtener("usda")
    return {
        "bam_alimentos": len(bam) if bam is not None else 0,
        "usda": "sin_cargar" if usda is None else "desactivado" if isinstance(usda, USDADesactivado) else "activo",
    }


def _modelo_lenguaje(estado) -> dict:
    """Qué LLM atiende el texto y el asistente, para detectar si quedó el falso por falta de IA_LLM.

    Solo el tipo y el nombre del modelo: nunca la URL ni la clave.
    """
    from .llm import LLMFalso, LLMOpenAI, LLMTransformers

    llm = estado.obtener("llm")
    if llm is None:
        return {"tipo": "sin_cargar", "modelo": None}
    tipos = {LLMFalso: "falso", LLMOpenAI: "openai", LLMTransformers: "transformers"}
    tipo = next((t for clase, t in tipos.items() if isinstance(llm, clase)), "desconocido")
    return {"tipo": tipo, "modelo": getattr(llm, "nombre", None)}
