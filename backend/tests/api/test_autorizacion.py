"""IDOR: un usuario nunca puede ver ni tocar recursos de otro (RNF-SG-02)."""

import pytest

pytestmark = pytest.mark.django_db


def test_eliminar_cuenta_borra_todo(api, crear_usuario, catalogo, foto_valida):
    from panda.comidas.models import Comida
    from panda.identidad.models import Usuario

    ana = crear_usuario()
    api.force_authenticate(ana)
    api.post("/api/v1/estimaciones", {"foto": foto_valida}, format="multipart")
    assert api.delete("/api/v1/usuarios/me", {"password": "incorrecta1"}, format="json").status_code == 403
    assert api.delete("/api/v1/usuarios/me", {"password": "Panda2026segura"}, format="json").status_code == 204
    assert not Usuario.objects.filter(pk=ana.pk).exists() and Comida.objects.count() == 0
