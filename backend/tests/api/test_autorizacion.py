"""IDOR: un usuario nunca puede ver ni tocar recursos de otro (RNF-SG-02)."""

import pytest

pytestmark = pytest.mark.django_db


def test_recursos_ajenos_responden_404(api, crear_usuario, catalogo, foto_valida):
    ana = crear_usuario(email="ana@x.com")
    beto = crear_usuario(email="beto@x.com")
    api.force_authenticate(ana)
    comida = api.post("/api/v1/estimaciones", {"foto": foto_valida}, format="multipart").json()
    item = comida["items"][0]["id"]

    api.force_authenticate(beto)
    base = f"/api/v1/comidas/{comida['id']}"
    assert api.get(base).status_code == 404
    assert api.patch(base, {"estado": "confirmada"}, format="json").status_code == 404
    assert api.delete(base).status_code == 404
    assert api.get(f"{base}/foto").status_code == 404
    assert api.patch(f"{base}/items/{item}", {"porcionG": 10}, format="json").status_code == 404
    assert api.get(f"{base}/correcciones").status_code == 404


def test_eliminar_cuenta_borra_todo(api, crear_usuario, catalogo, foto_valida):
    from panda.comidas.models import Comida
    from panda.identidad.models import Usuario

    ana = crear_usuario()
    api.force_authenticate(ana)
    api.post("/api/v1/estimaciones", {"foto": foto_valida}, format="multipart")
    assert api.delete("/api/v1/usuarios/me", {"password": "incorrecta1"}, format="json").status_code == 403
    assert api.delete("/api/v1/usuarios/me", {"password": "Panda2026segura"}, format="json").status_code == 204
    assert not Usuario.objects.filter(pk=ana.pk).exists() and Comida.objects.count() == 0
