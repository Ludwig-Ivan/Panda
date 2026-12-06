import pytest

pytestmark = pytest.mark.django_db


def test_registro_manual_sin_foto(cliente, catalogo):
    r = cliente.post(
        "/api/v1/comidas", {"items": [{"nombre": "Agua de jamaica", "kcal100g": 40, "porcionG": 300}]}, format="json"
    )
    assert r.status_code == 201 and r.json()["origen"] == "manual" and r.json()["kcal"]["total"] == 120
