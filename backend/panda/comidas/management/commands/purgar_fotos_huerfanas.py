from datetime import timedelta

from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand
from django.utils import timezone

from panda.comidas.models import Comida


class Command(BaseCommand):
    help = "Borra de R2 las fotos que ya no tienen comida asociada."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **opciones):
        en_bd = set(Comida.objects.exclude(foto__isnull=True).exclude(foto="").values_list("foto", flat=True))
        hace_una_hora = timezone.now() - timedelta(hours=1)  # no tocar subidas en curso
        borradas = 0
        usuarios, _ = default_storage.listdir("usuarios")
        for usuario_id in usuarios:
            _, archivos = default_storage.listdir(f"usuarios/{usuario_id}/comidas")
            for nombre in archivos:
                clave = f"usuarios/{usuario_id}/comidas/{nombre}"
                if clave in en_bd or default_storage.get_modified_time(clave) > hace_una_hora:
                    continue
                if not opciones["dry_run"]:
                    default_storage.delete(clave)
                borradas += 1
        verbo = "Se borrarían" if opciones["dry_run"] else "Borradas"
        self.stdout.write(self.style.SUCCESS(f"{verbo}:{borradas}"))
