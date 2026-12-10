"""Contrato backend ↔ servicio de IA con el servicio REAL (sin simulaciones de HTTP) · T-267.

Corre solo cuando IA_INTEGRACION_URL apunta a un servicio de IA vivo; si no, se omite (la CI normal no lo necesita):

    docker compose --profile test run --rm integracion

Las aserciones revisan la FORMA de las respuestas, no los valores: deben pasar con IA_MODELO=falso y con siglip.
"""

import io
import os

import httpx
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from panda.comidas.models import Comida
from panda.estimacion.adaptadores.ia_propia import NOMBRE_PLATILLO, IAPropiaVisionProvider
from panda.estimacion.ia_cliente import ClienteIA, ErrorReenviado

URL = os.environ.get("IA_INTEGRACION_URL", "")
CLAVE = os.environ.get("IA_INTEGRACION_API_KEY", "")

pytestmark = [
    pytest.mark.integracion,
    pytest.mark.skipif(not URL or not CLAVE, reason="Sin IA_INTEGRACION_URL / IA_INTEGRACION_API_KEY"),
]


@pytest.fixture
def ia_real(settings):
    vision = {**settings.PANDA["VISION"], "PROVIDER": "ia_propia", "IA_SERVICE_URL": URL, "API_KEY": CLAVE}
    settings.PANDA = {**settings.PANDA, "VISION": vision}


def _foto(ancho=1280, alto=960, formato="JPEG") -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (ancho, alto), (190, 120, 60)).save(buffer, formato)
    return buffer.getvalue()


def test_el_servicio_esta_listo():
    r = httpx.get(f"{URL}/ready", timeout=5)
    assert r.status_code == 200, r.text
    assert set(r.json()["componentes"]) >= {"vision", "metricas", "compendios", "llm"}


def test_clave_incorrecta_responde_401():
    r = httpx.post(f"{URL}/v1/texto/estimar", json={"texto": "100 g de arroz"}, headers={"X-API-Key": "mala"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "UNAUTHORIZED"


def test_adaptador_de_vision_entiende_la_respuesta_real(ia_real):
    resultado = IAPropiaVisionProvider().identificar(_foto(), timeout_s=10)
    if resultado.es_comida:  # con IA_FILTRO_COMIDA=siglip una foto lisa puede no ser comida: ambas son válidas
        (alimento,) = resultado.alimentos
        assert alimento.nombre == NOMBRE_PLATILLO and 1 <= alimento.gramos <= 2000
        assert 0 <= alimento.confianza <= 1 and 0 <= alimento.kcal_100g_estimada <= 900
    assert resultado.proveedor == "ia_propia" and resultado.modelo_version


@pytest.mark.django_db
def test_foto_de_punta_a_punta_crea_la_comida(ia_real, cliente, catalogo):
    foto = SimpleUploadedFile("comida.jpg", _foto(), content_type="image/jpeg")
    r = cliente.post("/api/v1/estimaciones", {"foto": foto}, format="multipart")
    assert r.status_code in (201, 422), r.content  # 422 solo si el filtro decide que no es comida
    if r.status_code == 201:
        assert r.json()["estado"] == "borrador" and Comida.objects.count() == 1
    else:
        assert r.json()["error"]["code"] == "NO_FOOD_DETECTED"


@pytest.mark.django_db
def test_panoramica_pasa_por_el_backend_y_la_ia(ia_real, cliente, catalogo):
    foto = SimpleUploadedFile("pano.jpg", _foto(4000, 1000), content_type="image/jpeg")
    r = cliente.post("/api/v1/estimaciones", {"foto": foto}, format="multipart")
    assert r.status_code != 503, r.content  # antes: la IA respondía IMAGE_TOO_SMALL y el usuario veía 503


@pytest.mark.django_db
def test_texto_incomprensible_se_reenvia(ia_real, cliente):
    r = cliente.post("/api/v1/comidas/texto", {"texto": "hola, ¿qué tal?"}, format="json")
    assert r.status_code == 422 and r.json()["error"]["code"] in {"TEXT_NOT_UNDERSTOOD", "FOOD_NOT_FOUND"}


@pytest.mark.django_db
def test_actividad_catalogo_y_calculo(ia_real, cliente):
    catalogo = cliente.get("/api/v1/actividad/catalogo")
    assert catalogo.status_code == 200, catalogo.content
    codigo = catalogo.json()["actividades"][0]["codigo"]
    r = cliente.post("/api/v1/actividad/calcular", {"kcal": 300, "codigo": codigo}, format="json")
    assert r.status_code == 200 and r.json()["minutos"] > 0


@pytest.mark.django_db
def test_asistente_responde(ia_real, cliente):
    r = cliente.post("/api/v1/asistente", {"mensaje": "¿Qué cené ayer?"}, format="json")
    assert r.status_code == 200 and isinstance(r.json()["respuesta"], str) and "enTema" in r.json()


def test_cliente_ia_y_esquema_de_texto(ia_real):
    try:
        datos = ClienteIA().estimar_texto("150 g de arroz blanco cocido")
    except ErrorReenviado as exc:  # sin BAM ni USDA el servicio responde FOOD_NOT_FOUND
        assert exc.codigo == "FOOD_NOT_FOUND"
        pytest.skip(f"Sin fuentes nutrimentales en el servicio de IA: {exc}")
    assert {"modelo", "alimentos", "no_encontrados", "totales", "avisos"} <= set(datos)
