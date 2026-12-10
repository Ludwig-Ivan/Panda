from django.conf import settings
from django.contrib.postgres.search import TrigramSimilarity
from django.core.cache import caches
from django.db.models import Q

from panda.dominio.recomendacion import ActividadCatalogo, Intensidad
from panda.dominio.texto import normalizar

from .models import Actividad, Alimento

CLAVE_ACTIVIDADES = "catalogo_actividades"


def buscar_alimentos(q: str, limit: int = 10) -> list[Alimento]:
    """Autocompletado para corregir o agregar alimentos (GET /alimentos)."""
    n = normalizar(q)
    return list(
        Alimento.objects.filter(activo=True)
        .annotate(sim=TrigramSimilarity("nombre_normalizado", n))
        .filter(Q(nombre_normalizado__contains=n) | Q(alias__contains=[n]) | Q(sim__gte=0.3))
        .order_by("-sim", "nombre")[:limit]
    )


def mapear_nombre(nombre: str) -> Alimento | None:
    """Architecture C-04, paso 3: exacto por nombre o alias → similitud trigram ≥ umbral → None."""
    n = normalizar(nombre)
    if not n:
        return None
    activos = Alimento.objects.filter(activo=True)
    exacto = activos.filter(Q(nombre_normalizado=n) | Q(alias__contains=[n])).first()
    if exacto:
        return exacto
    umbral = settings.PANDA["ESTIMACION"]["SIMILITUD_MINIMA"]
    return (
        activos.filter(nombre_normalizado__trigram_similar=n)  # usa el índice GIN
        .annotate(sim=TrigramSimilarity("nombre_normalizado", n))
        .filter(sim__gte=umbral)
        .order_by("-sim")
        .first()
    )


def catalogo_actividades() -> list[ActividadCatalogo]:
    """Catálogo activo como objetos de dominio, en caché local 10 min."""
    cache = caches["local"]
    datos = cache.get(CLAVE_ACTIVIDADES)
    if datos is None:
        datos = [
            ActividadCatalogo(
                a.id,
                a.nombre,
                float(a.met),
                Intensidad(a.intensidad),
                float(a.met_60) if a.met_60 is not None else None,
            )
            for a in Actividad.objects.filter(activo=True)
        ]
        cache.set(CLAVE_ACTIVIDADES, datos, 600)
    return datos


def invalidar_catalogo_actividades() -> None:
    caches["local"].delete(CLAVE_ACTIVIDADES)
