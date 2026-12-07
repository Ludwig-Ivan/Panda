from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from panda.comidas.models import Comida, EstadoComida
from panda.comun.almacenamiento import borrar_fotos_al_confirmar


class Command(BaseCommand):
    help = "Elimina comidas en borrador con más de 24 h y sus fotos (RD-07)."

    def handle(self, *args, **opciones):
        limite = timezone.now() - timedelta(hours=settings.PANDA["BORRADOR_TTL_HORAS"])
        with transaction.atomic():
            qs = Comida.objects.filter(estado=EstadoComida.BORRADOR, created_at__lt=limite)
            claves = list(qs.exclude(foto__isnull=True).exclude(foto="").values_list("foto", flat=True))
            total, _ = qs.delete()
            borrar_fotos_al_confirmar(claves)
        self.stdout.write(self.style.SUCCESS(f"Registros eliminados:{total}; fotos:{len(claves)}"))
