from django.contrib import admin

from panda.catalogos.models import Actividad, Alimento


def test_admin_solo_expone_catalogos():
    assert set(admin.site._registry) == {Alimento, Actividad}  # RNF-SG-08: sin datos personales


def test_los_catalogos_no_se_borran_desde_el_admin(rf):
    assert admin.site._registry[Alimento].has_delete_permission(rf.get("/")) is False
    assert admin.site._registry[Actividad].has_delete_permission(rf.get("/")) is False
