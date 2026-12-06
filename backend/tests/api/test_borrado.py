import pytest

pytestmark = pytest.mark.django_db


def test_eliminar_foto_conserva_la_comida(cliente, comida):
    base = f"/api/v1/comidas/{comida['id']}"
    assert cliente.delete(f"{base}/foto").status_code == 204
    assert cliente.get(base).json()["fotoGuardada"] is False
