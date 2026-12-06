# tests/api/test_comidas.py
import pytest

from panda.comidas.models import Correccion

pytestmark = pytest.mark.django_db
# El fixture `comida` está en tests/conftest.py (Paso 17.2).


def test_corregir_porcion_recalcula_y_audita(cliente, comida):
    item = comida["items"][1]
    r = cliente.patch(f"/api/v1/comidas/{comida['id']}/items/{item['id']}", {"porcionG": 300}, format="json")
    assert r.status_code == 200
    nuevo = next(i for i in r.json()["items"] if i["id"] == item["id"])
    assert nuevo["kcal"] == 267 and nuevo["origen"] == "usuario" and nuevo["confianza"] is None
    assert r.json()["kcal"]["total"] == 580
    assert Correccion.objects.filter(comida_id=comida["id"], tipo="editar").count() == 1


# def test_no_se_puede_quitar_el_ultimo_item_de_una_comida_confirmada(cliente, comida):
#     base = f"/api/v1/comidas/{comida['id']}"
#     cliente.delete(f"{base}/items/{comida['items'][0]['id']}")
#     cliente.patch(base, {"estado": "confirmada"}, format="json")
#     r = cliente.delete(f"{base}/items/{comida['items'][1]['id']}")
#     assert r.status_code == 409 and r.json()["error"]["code"] == "LAST_ITEM"


def test_historial_solo_confirmadas_y_paginado(cliente, comida):
    assert cliente.get("/api/v1/comidas").json()["data"] == []
    cliente.patch(f"/api/v1/comidas/{comida['id']}", {"estado": "confirmada"}, format="json")
    r = cliente.get("/api/v1/comidas?limit=1").json()
    assert len(r["data"]) == 1 and r["meta"]["limit"] == 1


# def test_borrado_masivo_exige_confirmacion(cliente, comida):
#     assert cliente.delete("/api/v1/comidas").json()["error"]["code"] == "CONFIRMATION_REQUIRED"
#     assert cliente.delete("/api/v1/comidas", HTTP_X_CONFIRM="eliminar-historial").status_code == 204


def test_detalle_sin_consultas_n_mas_1(cliente, comida, django_assert_max_num_queries):
    with django_assert_max_num_queries(4):
        cliente.get(f"/api/v1/comidas/{comida['id']}")
