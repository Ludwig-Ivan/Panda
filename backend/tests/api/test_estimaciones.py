import pytest

from panda.comidas.models import Comida
from panda.estimacion import services as estimacion
from panda.estimacion.adaptadores.fake import FakeVisionProvider
from panda.estimacion.puertos import ErrorVisionTransitorio, ResultadoVision

pytestmark = pytest.mark.django_db


def test_flujo_completo(cliente, catalogo, foto_valida):
    r = cliente.post("/api/v1/estimaciones", {"foto": foto_valida}, format="multipart")
    assert r.status_code == 201, r.json()
    datos = r.json()
    assert datos["kcal"] == {"total": 450, "min": 350, "max": 560}
    assert datos["estado"] == "borrador" and datos["fotoGuardada"] is True
    assert len(datos["recomendacion"]["actividades"]) == 3
    assert r["Location"] == f"/api/v1/comidas/{datos['id']}"
    comida = Comida.objects.get(pk=datos["id"])
    assert comida.estimacion_original["kcal"]["total"] == 450  # RNF-CU-05


def test_idempotencia(cliente, catalogo, foto_valida):
    clave = "6a4b1c22-8f0e-4b8e-9d55-2c7d1e0f9a10"
    r1 = cliente.post("/api/v1/estimaciones", {"foto": foto_valida}, format="multipart", HTTP_IDEMPOTENCY_KEY=clave)
    foto_valida.seek(0)
    r2 = cliente.post("/api/v1/estimaciones", {"foto": foto_valida}, format="multipart", HTTP_IDEMPOTENCY_KEY=clave)
    assert r1.json()["id"] == r2.json()["id"] and Comida.objects.count() == 1


def test_imagen_pequena(cliente, catalogo, foto_pequena):
    r = cliente.post("/api/v1/estimaciones", {"foto": foto_pequena}, format="multipart")
    assert r.json()["error"]["code"] == "IMAGE_TOO_SMALL"


def test_sin_comida(cliente, catalogo, foto_valida, monkeypatch):
    monkeypatch.setattr(
        estimacion, "obtener_proveedor", lambda: FakeVisionProvider(ResultadoVision(False, [], "fake", "1"))
    )
    r = cliente.post("/api/v1/estimaciones", {"foto": foto_valida}, format="multipart")
    assert r.status_code == 422 and r.json()["error"]["code"] == "NO_FOOD_DETECTED"


def test_vision_caida(cliente, catalogo, foto_valida, monkeypatch):
    class Caido:
        nombre = "caido"

        def identificar(self, imagen, timeout_s):
            raise ErrorVisionTransitorio()

    monkeypatch.setattr(estimacion, "obtener_proveedor", lambda: Caido())
    r = cliente.post("/api/v1/estimaciones", {"foto": foto_valida}, format="multipart")
    assert r.status_code == 503 and r["Retry-After"] == "30"


def test_requiere_perfil(api, crear_usuario, catalogo, foto_valida):
    api.force_authenticate(crear_usuario(email="sin@perfil.com", completo=False))
    r = api.post("/api/v1/estimaciones", {"foto": foto_valida}, format="multipart")
    assert r.status_code == 409 and r.json()["error"]["code"] == "PROFILE_INCOMPLETE"


def test_la_recomendacion_usa_la_edad_del_perfil(cliente, usuario, catalogo, foto_valida):
    # ADR-01: con 60 años o más, K = 2.7 → más minutos para las mismas kcal; la versión de la fórmula queda guardada.
    joven = cliente.post("/api/v1/estimaciones", {"foto": foto_valida}, format="multipart").json()["recomendacion"]
    usuario.perfil.edad = 65
    usuario.perfil.save()
    foto_valida.seek(0)
    mayor = cliente.post("/api/v1/estimaciones", {"foto": foto_valida}, format="multipart").json()["recomendacion"]
    assert joven["formulaVersion"] == mayor["formulaVersion"] == "met-neto-v2"
    minutos = {a["nombre"]: a["duracionMin"] for a in joven["actividades"]}
    assert all(a["duracionMin"] > minutos[a["nombre"]] for a in mayor["actividades"] if a["nombre"] in minutos)
