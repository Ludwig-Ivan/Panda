from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from panda.comidas.models import Comida

pytestmark = pytest.mark.django_db


def test_purga_solo_borradores_de_mas_de_24_h(cliente, comida):
    Comida.objects.filter(pk=comida["id"]).update(created_at=timezone.now() - timedelta(hours=25))
    reciente = cliente.post(
        "/api/v1/comidas", {"items": [{"nombre": "Agua de jamaica", "kcal100g": 40, "porcionG": 300}]}, format="json"
    ).json()
    call_command("purgar_borradores")
    assert [str(i) for i in Comida.objects.values_list("id", flat=True)] == [reciente["id"]]
