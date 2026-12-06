"""POST /v1/texto/estimar (T-218).

Ruta síncrona a propósito: FastAPI la corre en su pool de hilos, así las llamadas al LLM y a USDA no bloquean el
event loop. El texto del usuario no se registra en ningún log.
"""

import time

from fastapi import APIRouter, Depends, Request

from ..errores import ModeloNoListo
from ..llm import ErrorLLM
from ..seguridad import requiere_api_key
from . import servicio
from .esquemas import EntradaTexto, RespuestaTexto

router = APIRouter(prefix="/v1/texto", tags=["Texto"], dependencies=[Depends(requiere_api_key)])

RESPUESTAS = {
    401: {"description": "Falta X-API-Key o no es válida"},
    422: {
        "description": "TEXT_NOT_UNDERSTOOD (el modelo no devolvió ingredientes válidos tras un reintento), "
        "FOOD_NOT_FOUND (ningún ingrediente está en la BAM ni en USDA) o VALIDATION_ERROR"
    },
    503: {"description": "El modelo de lenguaje no está cargado o no responde"},
}


@router.post("/estimar", response_model=RespuestaTexto, responses=RESPUESTAS)
def estimar(request: Request, entrada: EntradaTexto) -> RespuestaTexto:
    estado = request.app.state.estado
    llm, bam, usda = estado.obtener("llm"), estado.obtener("bam"), estado.obtener("usda")
    if llm is None or bam is None or usda is None:
        raise ModeloNoListo("El modelo de lenguaje todavía no está cargado.")
    inicio = time.monotonic()
    try:
        resultado = servicio.estimar(llm, bam, usda, entrada.texto)
    except ErrorLLM as exc:
        raise ModeloNoListo("El modelo de lenguaje no responde. Intenta de nuevo en un momento.") from exc
    return RespuestaTexto(modelo=llm.nombre, latencia_ms=round((time.monotonic() - inicio) * 1000), **resultado)
