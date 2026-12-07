import httpx
import pytest
from django.core.cache import cache

from panda.estimacion import salud_ia


@pytest.fixture(autouse=True)
def _cache_limpia():
    cache.delete(salud_ia.CLAVE_CACHE)
    yield
    cache.delete(salud_ia.CLAVE_CACHE)


@pytest.fixture
def con_url(settings):
    settings.PANDA = {**settings.PANDA, "VISION": {**settings.PANDA["VISION"], "IA_SERVICE_URL": "http://ia:8000/"}}


def _simular(monkeypatch, respuesta):
    llamadas = []

    def falso_get(url, timeout):
        llamadas.append((url, timeout))
        if isinstance(respuesta, Exception):
            raise respuesta
        return httpx.Response(respuesta)

    monkeypatch.setattr(salud_ia.httpx, "get", falso_get)
    return llamadas


def test_sin_url_no_consulta(settings, monkeypatch):
    settings.PANDA = {**settings.PANDA, "VISION": {**settings.PANDA["VISION"], "IA_SERVICE_URL": ""}}
    llamadas = _simular(monkeypatch, 200)
    assert salud_ia.estado_servicio_ia() == "sin_configurar" and llamadas == []


@pytest.mark.parametrize(("status", "estado"), [(200, "ok"), (503, "cargando"), (500, "caido")])
def test_traduce_el_codigo_de_ready(con_url, monkeypatch, status, estado):
    llamadas = _simular(monkeypatch, status)
    assert salud_ia.estado_servicio_ia() == estado
    assert llamadas == [("http://ia:8000/ready", salud_ia.TIMEOUT_S)]  # sin la diagonal doble


def test_sin_respuesta_es_caido_y_se_cachea(con_url, monkeypatch):
    llamadas = _simular(monkeypatch, httpx.ConnectError("sin red"))
    assert salud_ia.estado_servicio_ia() == "caido"
    assert salud_ia.estado_servicio_ia() == "caido"
    assert len(llamadas) == 1  # la segunda vez sale de la caché


@pytest.mark.django_db
def test_health_sigue_en_200_con_la_ia_caida(con_url, monkeypatch, client):
    _simular(monkeypatch, httpx.ConnectError("sin red"))
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["checks"]["servicio_ia"] == "caido"
