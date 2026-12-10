"""Guarda en el historial la comida estimada a partir de una descripción (HU-86, criterio 3).

El servicio de IA no guarda nada; el backend crea la Comida en borrador, como con la foto, para que la persona la
revise y la confirme. Las kcal de cada alimento vienen de una tabla de composición (BAM o USDA), no del modelo:
se guardan con fuente «catalogo» y el rango sale de `dominio.calorias`, igual que el resto de Panda.
Confianza: 0.90 si la persona dio los gramos y 0.60 si la porción la estimó el modelo (bajo el umbral de revisión
sería < 0.50, así que una porción estimada amplía el rango pero no obliga a revisar).
"""

from decimal import Decimal
from typing import Any

from django.db import transaction
from django.utils import timezone

from panda.comidas.models import Comida, ComidaItem, EstadoComida, FuenteKcal, OrigenComida, OrigenItem
from panda.comun.errores import ErrorValidacion
from panda.dominio.calorias import EntradaItem, calcular_item, totalizar
from panda.dominio.calorias import FuenteKcal as FuenteDominio

CONFIANZA_INDICADA = 0.90
CONFIANZA_ESTIMADA = 0.60
GRAMOS_MIN, GRAMOS_MAX = 1.0, 2000.0  # ck_comida_items_porcion
KCAL_MAX_COMIDA = 5000  # ck_comidas_kcal: una comida no puede pasar de 5000 kcal


def crear_comida_desde_texto(usuario, resultado: dict[str, Any], consumida_at=None) -> Comida:
    items = []
    for a in resultado["alimentos"]:
        gramos = min(max(float(a["gramos"]), GRAMOS_MIN), GRAMOS_MAX)
        kcal_100g = round(float(a["kcal"]) / gramos * 100, 2) if gramos else 0.0
        confianza = CONFIANZA_INDICADA if a["porcion"] == "indicada" else CONFIANZA_ESTIMADA
        calculado = calcular_item(
            EntradaItem(gramos, kcal_100g, confianza, FuenteDominio.CATALOGO, capturado_por_usuario=False)
        )
        items.append((a, gramos, kcal_100g, confianza, calculado))
    total = totalizar(c for *_, c in items)
    if total.total > KCAL_MAX_COMIDA:  # sin esto el CHECK de la BD respondería 500 (T-263)
        raise ErrorValidacion(
            "La descripción suma más de 5000 kcal. Regístrala en varias comidas.",
            details=[{"field": "texto", "issue": "kcal_fuera_de_rango", "kcal": total.total}],
            status_code=422,
        )

    with transaction.atomic():
        comida = Comida.objects.create(
            usuario=usuario,
            estado=EstadoComida.BORRADOR,
            origen=OrigenComida.TEXTO,
            consumida_at=consumida_at or timezone.now(),
            kcal_total=total.total,
            kcal_min=total.min,
            kcal_max=total.max,
            estimacion_original=resultado,  # para auditar correcciones, como con la foto
            proveedor_vision="ia_texto",
            modelo_version=str(resultado.get("modelo", ""))[:80],
        )
        ComidaItem.objects.bulk_create(
            [
                ComidaItem(
                    comida=comida,
                    nombre=f"{a['ingrediente']}"[:100],
                    porcion_g=Decimal(str(round(gramos, 1))),
                    kcal_100g=Decimal(str(kcal_100g)),
                    kcal=c.kcal,
                    kcal_min=c.kcal_min,
                    kcal_max=c.kcal_max,
                    confianza=Decimal(str(confianza)),
                    origen=OrigenItem.IA,
                    fuente_kcal=FuenteKcal.CATALOGO,
                )
                for a, gramos, kcal_100g, confianza, c in items
            ]
        )
    return comida
