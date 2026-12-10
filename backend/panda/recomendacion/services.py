from django.conf import settings

from panda.catalogos.services import catalogo_actividades
from panda.dominio.recomendacion import NivelActividad, ParametrosRecomendacion, recomendar
from panda.identidad.models import Perfil, PreferenciaActividad

from .models import Recomendacion, RecomendacionItem


def parametros() -> ParametrosRecomendacion:
    cfg = settings.PANDA["RECOMENDACION"]
    return ParametrosRecomendacion(
        max_continua_min=cfg["MAX_CONTINUA_MIN"],
        sesion_fraccion_min=cfg["SESION_FRACCION_MIN"],
        max_total_min=cfg["MAX_TOTAL_MIN"],
        max_actividades=cfg["MAX_ACTIVIDADES"],
        minimo_deseado=cfg["MINIMO_DESEADO"],
    )


def regenerar_recomendacion(comida, perfil: Perfil) -> Recomendacion:
    """RD-05: una sola recomendación vigente por comida; se reemplaza en la misma transacción."""
    preferidas = set(
        PreferenciaActividad.objects.filter(usuario_id=comida.usuario_id).values_list("actividad_id", flat=True)
    )
    reco = recomendar(
        kcal_objetivo=comida.kcal_total,
        peso_kg=float(perfil.peso_kg),
        nivel=NivelActividad(perfil.nivel_actividad),
        catalogo=catalogo_actividades(),
        preferidas=preferidas,
        p=parametros(),
        edad=perfil.edad,  # ADR-01: K y MET según la edad (met-neto-v2)
    )
    Recomendacion.objects.filter(comida=comida).delete()
    modelo = Recomendacion.objects.create(
        comida=comida,
        kcal_objetivo=reco.kcal_objetivo,
        peso_kg_usado=perfil.peso_kg,  # instantánea: cambiar el perfil no altera el historial
        formula_version=reco.formula_version,
    )
    RecomendacionItem.objects.bulk_create(
        [
            RecomendacionItem(
                recomendacion=modelo,
                actividad_id=a.actividad.id,
                orden=i,
                duracion_min=a.duracion_min,
                sesiones=a.sesiones,
                kcal_estimadas=a.kcal_estimadas,
                es_preferida=a.es_preferida,
            )
            for i, a in enumerate(reco.actividades, start=1)
        ]
    )
    return modelo
