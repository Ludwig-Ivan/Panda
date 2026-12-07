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
