import pytest

pytestmark = pytest.mark.django_db


def test_agregar_alimento_libre_queda_auditado(cliente, comida):
    base = f"/api/v1/comidas/{comida['id']}"
    r = cliente.post(f"{base}/items", {"nombre": "Agua de jamaica", "kcal100g": 40, "porcionG": 300}, format="json")
    assert r.status_code == 200
    nuevo = next(i for i in r.json()["items"] if i["nombre"] == "Agua de jamaica")
    assert nuevo["kcal"] == 120 and nuevo["fuenteKcal"] == "usuario"
    assert cliente.get(f"{base}/correcciones").json()["data"][0]["tipo"] == "agregar"


def test_recalcular_no_llama_a_vision(cliente, comida, monkeypatch):
    from panda.estimacion import services as estimacion

    monkeypatch.setattr(estimacion, "obtener_proveedor", lambda: pytest.fail("El recálculo no debe llamar a visión"))
    item = comida["items"][0]
    r = cliente.patch(f"/api/v1/comidas/{comida['id']}/items/{item['id']}", {"porcionG": 100}, format="json")
    assert r.status_code == 200 and r.json()["kcal"]["total"] == 310
