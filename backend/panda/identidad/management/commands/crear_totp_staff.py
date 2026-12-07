from django.core.management.base import BaseCommand, CommandError
from django_otp.plugins.otp_totp.models import TOTPDevice

from panda.identidad.models import Usuario


class Command(BaseCommand):
    help = "Crea el dispositivo TOTP de un usuario staff e imprime la URL otpauth:// para la app autenticadora."

    def add_arguments(self, parser):
        parser.add_argument("email")

    def handle(self, *args, **opciones):
        usuario = Usuario.objects.filter(email=opciones["email"].lower(), is_staff=True).first()
        if usuario is None:
            raise CommandError("No existe un usuario staff con ese correo")
        TOTPDevice.objects.filter(user=usuario).delete()
        dispositivo = TOTPDevice.objects.create(user=usuario, name="principal", confirmed=True)
        self.stdout.write(dispositivo.config_url)
