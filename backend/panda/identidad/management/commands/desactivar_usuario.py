from django.core.management.base import BaseCommand, CommandError

from panda.identidad.models import Usuario
from panda.identidad.tokens import revocar_sesiones


class Command(BaseCommand):
    help = "Desactiva o reactiva una cuenta por correo y cierra sus sesiones. Solo imprime el id."

    def add_arguments(self, parser):
        parser.add_argument("email")
        parser.add_argument("--reactivar", action="store_true")

    def handle(self, *args, **opciones):
        usuario = Usuario.objects.filter(email=opciones["email"].strip().lower()).first()
        if usuario is None:
            raise CommandError("No existe una cuenta con ese correo")
        usuario.is_active = bool(opciones["reactivar"])
        usuario.save(update_fields=["is_active", "updated_at"])
        if not usuario.is_active:
            revocar_sesiones(usuario.pk)  # el access vence en ≤ 15 min y JWT revisa is_active
        estado = "reactivada" if usuario.is_active else "desactivada"
        self.stdout.write(self.style.SUCCESS(f"Cuenta{usuario.pk}{estado}"))
