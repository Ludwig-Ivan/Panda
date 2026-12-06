"""Elige el proveedor de visión según VISION_PROVIDER y lo envuelve con la resiliencia (HU-74).

VISION_PROVIDER acepta un alias (`fake`, `ia_propia`) o la ruta completa de una clase.
"""

from django.conf import settings
from django.utils.module_loading import import_string

from .puertos import VisionProvider
from .resiliencia import ProveedorResiliente, breaker

ALIAS = {
    "fake": "panda.estimacion.adaptadores.fake.FakeVisionProvider",
    "ia_propia": "panda.estimacion.adaptadores.ia_propia.IAPropiaVisionProvider",
}


def ruta_proveedor() -> str:
    valor = settings.PANDA["VISION"]["PROVIDER"]
    return ALIAS.get(valor, valor)


def proveedor_vision() -> VisionProvider:
    cfg = settings.PANDA["VISION"]
    interno = import_string(ruta_proveedor())()
    return ProveedorResiliente(
        interno, breaker(), reintentos=cfg["REINTENTOS"], min_restante_s=cfg["MIN_RESTANTE_REINTENTO_S"]
    )
