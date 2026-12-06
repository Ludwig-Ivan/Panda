"""T-228 (HU-87): logs sin datos personales, request id y métricas para las alertas."""

import json
import logging

from app.observabilidad import FormatoJSON

from .conftest import imagen_bytes


def test_metricas_por_plantilla_de_ruta(cliente, auth):
    cliente.get("/v1/actividad/catalogo?edad=35", headers=auth)
    cliente.get("/v1/actividad/catalogo?edad=35")  # 401
    cliente.get("/no-existe/123")
    texto = cliente.get("/metrics").text
    assert 'ia_peticiones_total{metodo="GET",ruta="/v1/actividad/catalogo",status="200"} 1.0' in texto
    assert 'ia_peticiones_total{metodo="GET",ruta="/v1/actividad/catalogo",status="401"} 1.0' in texto
    assert 'ruta="sin_ruta",status="404"' in texto and "no-existe" not in texto and "edad=35" not in texto
    assert "ia_latencia_segundos_bucket" in texto and "ia_listo 1.0" in texto


def test_listo_en_0_mientras_carga(cliente):
    cliente.app.state.estado.pendientes.add("vision")
    assert "ia_listo 0.0" in cliente.get("/metrics").text


def test_log_por_peticion_sin_datos_personales(cliente, auth, caplog):
    with caplog.at_level(logging.INFO, logger="ia.peticiones"):
        cliente.get("/v1/actividad/catalogo?edad=35&categoria=Caminar", headers=auth)
        cliente.post(
            "/v1/vision/estimar", files={"foto": ("mi-foto-privada.jpg", imagen_bytes(), "image/jpeg")}, headers=auth
        )
    registros = [r for r in caplog.records if r.name == "ia.peticiones"]
    assert [(r.ruta, r.status) for r in registros] == [("/v1/actividad/catalogo", 200), ("/v1/vision/estimar", 200)]
    # Solo los logs del servicio: el cliente de pruebas (httpx2) registra su propia URL y no cuenta
    del_servicio = [r for r in caplog.records if not r.name.startswith("httpx")]
    todo = " ".join(r.getMessage() + str(r.__dict__) for r in del_servicio)
    for privado in ("edad=35", "Caminar", "mi-foto-privada", auth["X-API-Key"]):
        assert privado not in todo


def test_health_y_ready_no_llenan_los_logs(cliente, caplog):
    with caplog.at_level(logging.INFO, logger="ia.peticiones"):
        cliente.get("/health")
        cliente.get("/ready")
    assert not [r for r in caplog.records if r.name == "ia.peticiones"]


def test_request_id(cliente):
    assert cliente.get("/health", headers={"X-Request-ID": "abc-123"}).headers["x-request-id"] == "abc-123"
    generado = cliente.get("/health", headers={"X-Request-ID": "<script>"}).headers["x-request-id"]
    assert generado != "<script>" and generado.isalnum()


def test_formato_json():
    registro = logging.LogRecord("ia.peticiones", logging.INFO, __file__, 1, "peticion", None, None)
    registro.ruta, registro.status, registro.duracion_ms = "/v1/vision/estimar", 200, 812
    datos = json.loads(FormatoJSON().format(registro))
    assert datos["mensaje"] == "peticion" and datos["ruta"] == "/v1/vision/estimar" and datos["duracion_ms"] == 812
    assert datos["nivel"] == "INFO" and datos["ts"].endswith("Z")
