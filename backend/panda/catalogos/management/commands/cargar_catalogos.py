import csv
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from panda.catalogos.models import Actividad, Alimento, FuenteAlimento
from panda.dominio.texto import normalizar


class Command(BaseCommand):
    help = "Carga o actualiza los catálogos desde data/*.csv. Se puede ejecutar varias veces."

    def add_arguments(self, parser):
        parser.add_argument("--dir", default=str(settings.BASE_DIR / "data"))
        parser.add_argument(
            "--compendios-dir",
            default=str(settings.BASE_DIR.parent / "ia-service" / "data"),
            help="Fuente canónica de METs (compendios IA). Si existe, met/met_60 se toman de ahí.",
        )

    @transaction.atomic
    def handle(self, *args, **opciones):
        base = Path(opciones["dir"])
        compendios = self._leer_compendios(Path(opciones["compendios_dir"]))
        # FDC primero y curados después: si un nombre se repite, gana el curado
        n_alimentos = self._alimentos(base / "alimentos_fdc.csv", FuenteAlimento.FDC)
        n_alimentos += self._alimentos(base / "alimentos_curados.csv", FuenteAlimento.CURADO)
        n_actividades = self._actividades(base / "actividades_met.csv", compendios)
        self.stdout.write(self.style.SUCCESS(f"Alimentos:{n_alimentos} · Actividades:{n_actividades}"))

    def _filas(self, ruta: Path):
        if not ruta.exists():
            self.stdout.write(self.style.WARNING(f"No existe{ruta.name}; se omite"))
            return []
        with ruta.open(encoding="utf-8") as archivo:
            return [f for f in csv.DictReader(archivo) if not f[next(iter(f))].startswith("#")]

    def _leer_compendios(self, directorio: Path) -> dict[str, dict[str, Decimal]]:
        """Fuente canónica de METs (ia-service compendios 2024). Retorna {codigo: {met, met_60}}."""
        adultos = directorio / "compendio_adultos_2024.csv"
        mayores = directorio / "compendio_adultos_mayores_2024.csv"
        if not adultos.exists() or not mayores.exists():
            return {}
        adultos_rows = {r["codigo"]: r for r in self._filas(adultos)}
        mayores_rows = {r["codigo"]: r for r in self._filas(mayores)}
        codigos = set(adultos_rows) & set(mayores_rows)
        return {c: {"met": Decimal(adultos_rows[c]["met"]), "met_60": Decimal(mayores_rows[c]["met"])} for c in codigos}

    def _alimentos(self, ruta: Path, fuente: str) -> int:
        filas = self._filas(ruta)
        for fila in filas:
            Alimento.objects.update_or_create(
                nombre_normalizado=normalizar(fila["nombre"]),
                defaults={
                    "nombre": fila["nombre"].strip(),
                    "alias": [a for a in fila.get("alias", "").split("|") if a.strip()],
                    "kcal_100g": Decimal(fila["kcal_100g"]),
                    "porcion_tipica_g": Decimal(fila["porcion_tipica_g"]) if fila.get("porcion_tipica_g") else None,
                    "fuente": fuente,
                    "fuente_ref": fila.get("fuente_ref") or None,
                    "activo": True,
                },
            )
        return len(filas)

    def _actividades(self, ruta: Path, compendios: dict[str, dict[str, Decimal]] | None = None) -> int:
        filas = self._filas(ruta)
        compendios = compendios or {}
        codigos = []
        for fila in filas:
            codigo = fila["codigo_compendium"].strip()
            fuente = compendios.get(codigo)
            met = fuente["met"] if fuente else Decimal(fila["met"])
            met_60 = fuente["met_60"] if fuente else (Decimal(fila["met_60"]) if fila.get("met_60") else None)
            Actividad.objects.update_or_create(
                codigo_compendium=codigo,
                defaults={
                    "nombre": fila["nombre"].strip(),
                    "met": met,
                    "met_60": met_60,
                    "intensidad": fila["intensidad"].strip(),
                    "activo": True,
                },
            )
            codigos.append(codigo)
        # Las que ya no están en el CSV se desactivan; no se borran porque puede haber recomendaciones que las citen.
        Actividad.objects.exclude(codigo_compendium__in=codigos).update(activo=False)
        return len(filas)
