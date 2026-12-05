import pytest

from panda.catalogos.services import mapear_nombre

pytestmark = pytest.mark.django_db


def test_busqueda_sin_acentos_ni_mayusculas(cliente, catalogo):
    r = cliente.get("/api/v1/alimentos", {"q": "FRIJOL"})
    assert r.status_code == 200 and r.json()["data"][0]["nombre"] == "Frijoles de la olla"


def test_busqueda_exige_dos_caracteres(cliente):
    r = cliente.get("/api/v1/alimentos", {"q": "f"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "BAD_REQUEST"


def test_actividades_ordenadas_por_met(cliente, catalogo):
    mets = [a["met"] for a in cliente.get("/api/v1/actividades").json()["data"]]
    assert mets == sorted(mets) and len(mets) == 3


def test_mapear_nombre_por_alias_y_similitud(catalogo):
    assert mapear_nombre("frijoles").nombre == "Frijoles de la olla"
    assert mapear_nombre("Tacos de pollo con salsa").nombre == "Tacos de pollo"
    assert mapear_nombre("sushi") is None
