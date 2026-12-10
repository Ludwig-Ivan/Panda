"""Crea la tabla `django_cache` de la caché compartida (throttling e idempotencia).

Antes solo existía si alguien corría `createcachetable` a mano: ni el Dockerfile ni el arranque lo hacían, y la
suite no lo detecta porque `config.settings.test` usa LocMemCache. Como migración se crea igual en local, Staging y
Producción. `createcachetable` es idempotente y no hace nada si no hay cachés de base de datos configuradas.
"""

from django.core.management import call_command
from django.db import migrations


def crear_tabla(apps, schema_editor):
    call_command("createcachetable", database=schema_editor.connection.alias, verbosity=0)


def borrar_tabla(apps, schema_editor):
    schema_editor.execute("DROP TABLE IF EXISTS django_cache")


class Migration(migrations.Migration):
    dependencies: list = []

    operations = [migrations.RunPython(crear_tabla, borrar_tabla)]