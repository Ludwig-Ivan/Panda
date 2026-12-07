"""POST /v1/asistente/responder (HU-63). No registra mensajes ni datos del perfil en los logs."""

import time

from fastapi import APIRouter, Depends, Request

from ..errores import ModeloNoListo
from ..llm import ErrorLLM
from ..seguridad import requiere_api_key
from . import servicio
from .esquemas import Pregunta, Respuesta

router = APIRouter(prefix="/v1/asistente", tags=["Asistente"], dependencies=[Depends(requiere_api_key)])


@router.post(
    "/responder",
    response_model=Respuesta,
    responses={401: {"description": "Falta X-API-Key"}, 503: {"description": "El modelo de lenguaje no responde"}},
)
def responder(request: Request, pregunta: Pregunta) -> Respuesta:
    llm = request.app.state.estado.obtener("llm")
    if llm is None:
        raise ModeloNoListo("El modelo de lenguaje todavía no está cargado.")
    inicio = time.monotonic()
    try:
        texto, en_tema = servicio.responder(llm, pregunta)
    except ErrorLLM as exc:
        raise ModeloNoListo("El asistente no está disponible en este momento. Intenta de nuevo.") from exc
    return Respuesta(
        respuesta=texto, en_tema=en_tema, modelo=llm.nombre, latencia_ms=round((time.monotonic() - inicio) * 1000)
    )
