"""Criterios de HU-63 (SCRUM-457): contexto propio, temas ajenos redirigidos y sin guardar nada."""

import logging

import pytest

from app.asistente import servicio
from app.asistente.esquemas import Contexto, Pregunta
from app.llm import ErrorLLM, LLMFalso

CONTEXTO = {
    "perfil": {"edad": 30, "sexo": "femenino", "peso_kg": 62, "estatura_cm": 165, "nivel_actividad": "ligero"},
    "comidas_hoy": [{"descripcion": "Tacos de pollo", "kcal": 420}, {"descripcion": "Licuado", "kcal": 230}],
}


def _preguntar(cliente, auth, mensaje, contexto=CONTEXTO, historial=None):
    cuerpo = {"mensaje": mensaje, "contexto": contexto, "historial": historial or []}
    return cliente.post("/v1/asistente/responder", json=cuerpo, headers=auth)


def _poner_llm(cliente, llm):
    cliente.app.state.estado.componentes["llm"] = llm


def test_responde_con_el_perfil_y_las_comidas_del_dia(cliente, auth):
    llm = LLMFalso()
    _poner_llm(cliente, llm)
    r = _preguntar(cliente, auth, "¿Cuántas calorías llevo hoy?", historial=[{"rol": "usuario", "texto": "hola"}])
    assert r.status_code == 200, r.text
    assert r.json()["en_tema"] is True and r.json()["respuesta"]
    sistema, usuario = llm.llamadas[-1]
    assert "Nunca recomiendas comer menos" in sistema
    assert "30 años" in usuario and "Tacos de pollo: 420 kcal" in usuario and "650 kcal en total" in usuario
    assert "Persona: hola" in usuario  # el historial se incluye


def test_pregunta_fuera_de_tema_se_redirige_sin_generar(cliente, auth):
    llm = LLMFalso()
    _poner_llm(cliente, llm)
    r = _preguntar(cliente, auth, "¿Quién ganó el partido de ayer?")
    assert r.json() == {**r.json(), "en_tema": False, "respuesta": servicio.REDIRECCION}
    assert len(llm.llamadas) == 1  # solo clasificó; no generó respuesta


def test_clasificacion_ilegible_cuenta_como_fuera_de_tema():
    llm = LLMFalso(lambda s, u: "no sé")
    texto, en_tema = servicio.responder(llm, Pregunta(mensaje="¿Qué como?"))
    assert (texto, en_tema) == (servicio.REDIRECCION, False)


def test_sin_perfil_ni_comidas():
    texto = servicio.describir_contexto(Contexto())
    assert "Aún no captura su perfil" in texto and "no ha registrado comidas" in texto


def test_validaciones_y_api_key(cliente, auth):
    assert _preguntar(cliente, auth, "").status_code == 422
    assert _preguntar(cliente, auth, "hola", contexto={"perfil": {**CONTEXTO["perfil"], "edad": 15}}).status_code == 422
    largo = [{"rol": "usuario", "texto": "x"}] * 11
    assert _preguntar(cliente, auth, "hola", historial=largo).status_code == 422
    assert cliente.post("/v1/asistente/responder", json={"mensaje": "hola"}).status_code == 401


def test_llm_caido_responde_503(cliente, auth):
    def caido(s, u):
        raise ErrorLLM("sin red")

    _poner_llm(cliente, LLMFalso(caido))
    assert _preguntar(cliente, auth, "¿Qué ceno?").status_code == 503


@pytest.mark.parametrize("mensaje", ["¿Qué ejercicio hago después de comer?", "Gracias, hola"])
def test_mensajes_en_tema_con_el_llm_falso(mensaje):
    assert servicio.esta_en_tema(LLMFalso(), mensaje)


def test_no_registra_mensajes_ni_datos(cliente, auth, caplog):
    _poner_llm(cliente, LLMFalso())
    with caplog.at_level(logging.DEBUG):
        _preguntar(cliente, auth, "¿Qué comida tiene proteína? dato-privado-123")
    assert "dato-privado-123" not in caplog.text and "Tacos de pollo" not in caplog.text
