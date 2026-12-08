"""HU-74 (SCRUM-637): adaptador real de visión, sin red (httpx.MockTransport)."""

import httpx
import pytest
from django.core.exceptions import ImproperlyConfigured

from panda.estimacion import fabrica
from panda.estimacion.adaptadores.fake import FakeVisionProvider
from panda.estimacion.adaptadores.ia_propia import NOMBRE_PLATILLO, IAPropiaVisionProvider
from panda.estimacion.puertos import ErrorVisionPermanente, ErrorVisionTransitorio
from panda.estimacion.resiliencia import CircuitBreaker, ProveedorResiliente, reiniciar_breaker

RESPUESTA_IA = {
    "modelo": {"nombre": "siglip2-caloriek-n5k", "version": "3f9a1c0b7d2e"},
    "nutrientes": {
        "calorias": {"valor": 412.3, "min": 340.6, "max": 484.0, "unidad": "kcal", "pct_mae": 17.4},
        "masa": {"valor": 298.1, "min": 249.9, "max": 346.3, "unidad": "g", "pct_mae": 16.2},
        "grasa": {"valor": 15.2, "min": 11.3, "max": 19.1, "unidad": "g", "pct_mae": 25.9},
        "carbohidrato": {"valor": 48.7, "min": 37.4, "max": 60.0, "unidad": "g", "pct_mae": 23.1},
        "proteina": {"valor": 22.9, "min": 17.6, "max": 28.2, "unidad": "g", "pct_mae": 23.3},
    },
    "avisos": [],
    "latencia_ms": 812,
}


def _proveedor(manejador):
    cliente = httpx.Client(transport=httpx.MockTransport(manejador))
    return IAPropiaVisionProvider(url="http://ia:8000/", api_key="clave", cliente=cliente)


def test_mapea_los_totales_a_un_platillo_estimado():
    vistas = []

    def manejador(req):
        vistas.append(req)
        return httpx.Response(200, json=RESPUESTA_IA)

    r = _proveedor(manejador).identificar(b"RIFF-webp", timeout_s=13)
    assert r.es_comida and r.proveedor == "ia_propia" and r.modelo_version == "siglip2-caloriek-n5k@3f9a1c0b7d2e"
    (a,) = r.alimentos
    assert a.nombre == NOMBRE_PLATILLO and a.gramos == 298.1 and a.confianza == 0.83
    assert a.kcal_100g_estimada == round(412.3 / 298.1 * 100, 2)  # 138.31 kcal/100 g
    req = vistas[0]
    assert str(req.url) == "http://ia:8000/v1/vision/estimar" and req.headers["X-API-Key"] == "clave"
    assert b'name="foto"' in req.content and b"image/webp" in req.content and b"RIFF-webp" in req.content
    assert req.extensions["timeout"]["read"] == 10  # nunca más de 10 s aunque el presupuesto sea mayor


def test_sin_masa_no_hay_comida():
    datos = {**RESPUESTA_IA, "nutrientes": {**RESPUESTA_IA["nutrientes"], "masa": {"valor": 0.2}}}
    r = _proveedor(lambda req: httpx.Response(200, json=datos)).identificar(b"x", 5)
    assert not r.es_comida and r.alimentos == []


def test_limites_de_la_base_de_datos():
    nutrientes = {**RESPUESTA_IA["nutrientes"], "masa": {"valor": 5000.0}, "calorias": {"valor": 99999, "pct_mae": 150}}
    r = _proveedor(lambda req: httpx.Response(200, json={**RESPUESTA_IA, "nutrientes": nutrientes})).identificar(
        b"x", 5
    )
    a = r.alimentos[0]
    assert a.gramos == 2000.0 and a.kcal_100g_estimada == 900.0 and a.confianza == 0.0


def _lanza(exc):
    def manejador(req):
        raise exc

    return manejador


@pytest.mark.parametrize(
    "manejador",
    [
        _lanza(httpx.ReadTimeout("lento")),
        _lanza(httpx.ConnectError("caído")),
        lambda req: httpx.Response(429),
        lambda req: httpx.Response(500),
        lambda req: httpx.Response(503, json={"error": {"code": "MODEL_NOT_READY"}}),
    ],
)
def test_errores_transitorios(manejador):
    with pytest.raises(ErrorVisionTransitorio):
        _proveedor(manejador).identificar(b"x", 5)


@pytest.mark.parametrize(
    "manejador",
    [
        lambda req: httpx.Response(401),
        lambda req: httpx.Response(403),
        lambda req: httpx.Response(413),
        lambda req: httpx.Response(415),
        lambda req: httpx.Response(422),
        lambda req: httpx.Response(200, text="<html>no es json</html>"),
        lambda req: httpx.Response(200, json=["lista"]),
        lambda req: httpx.Response(200, json={"nutrientes": {"calorias": {"valor": "mucho"}}}),
        lambda req: httpx.Response(200, json={"modelo": {}}),
    ],
)
def test_errores_permanentes(manejador):
    with pytest.raises(ErrorVisionPermanente):
        _proveedor(manejador).identificar(b"x", 5)


def test_sin_presupuesto_no_llama():
    llamadas = []
    with pytest.raises(ErrorVisionTransitorio):
        _proveedor(lambda req: llamadas.append(1) or httpx.Response(200, json=RESPUESTA_IA)).identificar(b"x", 0)
    assert llamadas == []


def test_reintenta_un_transitorio_dentro_de_proveedor_resiliente():
    respuestas = [httpx.Response(503), httpx.Response(200, json=RESPUESTA_IA)]
    resiliente = ProveedorResiliente(
        _proveedor(lambda req: respuestas.pop(0)), CircuitBreaker(5, 60, 30), reintentos=1, dormir=lambda s: None
    )
    assert resiliente.identificar(b"x", 13).es_comida


def test_requiere_configuracion(settings):
    settings.PANDA = {**settings.PANDA, "VISION": {**settings.PANDA["VISION"], "IA_SERVICE_URL": "", "API_KEY": ""}}
    with pytest.raises(ImproperlyConfigured):
        IAPropiaVisionProvider()


def test_fabrica_usa_el_alias(settings):
    reiniciar_breaker()
    vision = {**settings.PANDA["VISION"], "PROVIDER": "ia_propia", "IA_SERVICE_URL": "http://ia:8000", "API_KEY": "k"}
    settings.PANDA = {**settings.PANDA, "VISION": vision}
    p = fabrica.proveedor_vision()
    assert isinstance(p, ProveedorResiliente) and isinstance(p.interno, IAPropiaVisionProvider)
    settings.PANDA = {**settings.PANDA, "VISION": {**vision, "PROVIDER": "fake"}}
    assert isinstance(fabrica.proveedor_vision().interno, FakeVisionProvider)


def test_no_food_detected_es_resultado_sin_comida_y_no_abre_el_circuito():
    cuerpo = {"error": {"code": "NO_FOOD_DETECTED", "message": "No es comida.", "details": []}}
    breaker = CircuitBreaker(1, 60, 30)  # se abriría con un solo fallo
    resiliente = ProveedorResiliente(_proveedor(lambda req: httpx.Response(422, json=cuerpo)), breaker)
    resultado = resiliente.identificar(b"x", 13)
    assert resultado.es_comida is False and resultado.alimentos == []
    assert not breaker.abierto


def test_otros_422_siguen_siendo_permanentes():
    cuerpo = {"error": {"code": "IMAGE_TOO_SMALL", "message": "Pequeña.", "details": []}}
    with pytest.raises(ErrorVisionPermanente):
        _proveedor(lambda req: httpx.Response(422, json=cuerpo)).identificar(b"x", 5)


def test_el_servicio_de_estimacion_acepta_el_alias(settings):
    from panda.estimacion.services import obtener_proveedor

    settings.PANDA = {**settings.PANDA, "VISION": {**settings.PANDA["VISION"], "PROVIDER": "fake"}}
    assert isinstance(obtener_proveedor().interno, FakeVisionProvider)
