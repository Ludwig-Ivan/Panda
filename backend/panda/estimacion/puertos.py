"""Contrato entre el backend y cualquier proveedor de visión (RI-S-06, AD-05)."""

from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class AlimentoDetectado:
    nombre: str  # en español, como lo nombraría una persona
    gramos: float  # porción estimada
    confianza: float  # 0..1
    kcal_100g_estimada: float | None = None  # solo se usa si el alimento no está en el catálogo


@dataclass(frozen=True)
class ResultadoVision:
    es_comida: bool
    alimentos: list[AlimentoDetectado] = field(default_factory=list)
    proveedor: str = ""
    modelo_version: str = ""


class ErrorVisionTransitorio(Exception):
    """Timeout, 429 o 5xx: se puede reintentar."""


class ErrorVisionPermanente(Exception):
    """Respuesta inválida, credenciales incorrectas, etc.: no se reintenta."""


class VisionProvider(Protocol):
    nombre: str

    def identificar(self, imagen_webp: bytes, timeout_s: float) -> ResultadoVision:
        """Recibe SOLO la imagen re-codificada (sin EXIF ni datos del usuario: RI-S-09)."""
        ...
