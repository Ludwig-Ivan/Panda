import pytest

pytestmark = pytest.mark.django_db


def test_foto_en_json_para_etiquetas_img(cliente, comida):
    r = cliente.get(f"/api/v1/comidas/{comida['id']}/foto", {"redirect": "false"})
    assert r.status_code == 200 and r.json()["expiraEn"] == 600


def test_exportacion_incluye_las_comidas(cliente, comida):
    r = cliente.get("/api/v1/usuarios/me/exportacion")
    assert r.status_code == 200 and "attachment" in r["Content-Disposition"]
    assert r.json()["comidas"][0]["id"] == comida["id"]
