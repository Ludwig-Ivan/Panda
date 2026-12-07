# panda/identidad/management/commands/crear_usuario_demo.py
from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from panda.identidad.models import Consentimiento, Perfil, Usuario


class Command(BaseCommand):
    help = "Crea demo@panda.local / Panda2026demo con perfil y consentimientos (solo DEBUG)."

    def handle(self, *args, **opciones):
        if not settings.DEBUG:
            raise CommandError("Solo disponible con DEBUG=true")
        usuario, creado = Usuario.objects.get_or_create(
            email="demo@panda.local", defaults={"mayor_edad_declarado": True}
        )
        if creado:
            usuario.set_password("Panda2026demo")
            usuario.save()
        Perfil.objects.update_or_create(
            usuario=usuario,
            defaults={
                "edad": 30,
                "sexo": "no_indica",
                "peso_kg": Decimal("70"),
                "estatura_cm": Decimal("170"),
                "nivel_actividad": "moderado",
            },
        )
        for tipo, version in settings.PANDA["CONSENTIMIENTOS_VIGENTES"].items():
            Consentimiento.objects.get_or_create(usuario=usuario, tipo=tipo, version=version)
        self.stdout.write(self.style.SUCCESS("Usuario demo listo"))
