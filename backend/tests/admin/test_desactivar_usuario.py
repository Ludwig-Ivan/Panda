import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

pytestmark = pytest.mark.django_db


def test_desactivar_cierra_sesiones_y_bloquea_el_login(api, usuario):
    datos = {"email": usuario.email, "password": "Panda2026segura"}
    assert api.post("/api/v1/auth/login", datos, format="json").status_code == 200
    call_command("desactivar_usuario", usuario.email.upper())
    assert api.post("/api/v1/auth/refresh").status_code == 401
    assert api.post("/api/v1/auth/login", datos, format="json").status_code == 401


def test_reactivar_la_cuenta(usuario):
    call_command("desactivar_usuario", usuario.email)
    call_command("desactivar_usuario", usuario.email, "--reactivar")
    usuario.refresh_from_db()
    assert usuario.is_active


def test_correo_inexistente():
    with pytest.raises(CommandError):
        call_command("desactivar_usuario", "nadie@ejemplo.com")
