"""RNF-SG-08: el admin solo muestra catálogos. Se retiran los modelos de terceros que guardan datos de usuarios."""

from django.contrib import admin
from django.contrib.auth.models import Group
from django_otp.plugins.otp_totp.models import TOTPDevice
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

for modelo in (Group, TOTPDevice, OutstandingToken, BlacklistedToken):
    if admin.site.is_registered(modelo):
        admin.site.unregister(modelo)
