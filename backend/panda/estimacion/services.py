from dataclasses import dataclass

import structlog
from django.conf import settings
from django.utils.module_loading import import_string

from panda.catalogos.models import Alimento
from panda.catalogos.services import mapear_nombre
from panda.comun.errores import SinComidaDetectada, VisionNoDisponible
from panda.dominio import calorias as dc

from .puertos import AlimentoDetectado, ErrorVisionPermanente, ErrorVisionTransitorio, VisionProvider
from .resiliencia import ProveedorResiliente, breaker

log = structlog.get_logger(__name__)


@dataclass(frozen=True)
class ItemEstimado:
    alimento: Alimento | None
    nombre: str
    gramos: float
    kcal_100g: float
    confianza: float
    fuente: dc.FuenteKcal
    resultado: dc.ResultadoItem


@dataclass(frozen=True)
class Estimacion:
    items: list[ItemEstimado]
    total: dc.RangoKcal
    proveedor: str
    modelo_version: str
    original: dict  # se guarda intacto en comidas.estimacion_original (RNF-CU-05)


def obtener_proveedor() -> VisionProvider:
    cfg = settings.PANDA["VISION"]
    interno = import_string(cfg["PROVIDER"])()
    return ProveedorResiliente(interno, breaker(), cfg["REINTENTOS"], cfg["MIN_RESTANTE_REINTENTO_S"])


def _es_valido(a: AlimentoDetectado) -> bool:
    """Defensa ante salidas absurdas o manipuladas (prompt injection en la foto)."""
    return bool(a.nombre and a.nombre.strip()) and 1 <= a.gramos <= 2000 and 0 <= a.confianza <= 1


class EstimationService:
    def __init__(self, proveedor: VisionProvider | None = None):
        self.proveedor = proveedor or obtener_proveedor()

    def estimar(self, imagen_webp: bytes) -> Estimacion:
        cfg = settings.PANDA["ESTIMACION"]
        try:
            vision = self.proveedor.identificar(imagen_webp, timeout_s=settings.PANDA["VISION"]["PRESUPUESTO_S"])
        except (ErrorVisionTransitorio, ErrorVisionPermanente) as exc:
            log.warning("vision_no_disponible", proveedor=self.proveedor.nombre, error=type(exc).__name__)
            raise VisionNoDisponible(retry_after=30) from exc

        detectados = [a for a in vision.alimentos if _es_valido(a) and a.confianza >= cfg["CONFIANZA_MINIMA"]]
        if not vision.es_comida or not detectados:
            raise SinComidaDetectada()

        items: list[ItemEstimado] = []
        for det in detectados:
            gramos = round(det.gramos, 1)
            alimento = mapear_nombre(det.nombre)
            if alimento is not None:
                nombre, kcal_100g, fuente = alimento.nombre, float(alimento.kcal_100g), dc.FuenteKcal.CATALOGO
            elif det.kcal_100g_estimada is not None and 0 <= det.kcal_100g_estimada <= 900:
                nombre, kcal_100g, fuente = (
                    det.nombre.strip()[:100],
                    round(det.kcal_100g_estimada, 2),
                    dc.FuenteKcal.ESTIMADO_IA,
                )
            else:
                log.info("alimento_no_encontrado", nombre=det.nombre)  # sirve para ampliar el catálogo (AR-04)
                continue
            resultado = dc.calcular_item(
                dc.EntradaItem(gramos, kcal_100g, det.confianza, fuente, capturado_por_usuario=False)
            )
            items.append(ItemEstimado(alimento, nombre, gramos, kcal_100g, det.confianza, fuente, resultado))

        if not items:
            raise SinComidaDetectada()

        total = dc.totalizar(i.resultado for i in items)
        original = {
            "proveedor": vision.proveedor,
            "modelo_version": vision.modelo_version,
            "detectados": [vars(a) for a in vision.alimentos],
            "items": [
                {
                    "alimento_id": i.alimento.id if i.alimento else None,
                    "nombre": i.nombre,
                    "gramos": i.gramos,
                    "kcal_100g": i.kcal_100g,
                    "confianza": i.confianza,
                    "fuente_kcal": i.fuente.value,
                    "kcal": i.resultado.kcal,
                    "kcal_min": i.resultado.kcal_min,
                    "kcal_max": i.resultado.kcal_max,
                }
                for i in items
            ],
            "kcal": {"total": total.total, "min": total.min, "max": total.max},
        }
        return Estimacion(items, total, vision.proveedor, vision.modelo_version, original)
