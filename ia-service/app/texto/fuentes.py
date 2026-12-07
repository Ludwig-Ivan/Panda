"""Tipos compartidos por la BAM y USDA, y normalización de texto (igual que la celda 10B.2)."""

import re
import unicodedata
from dataclasses import dataclass


def normalizar(texto: str) -> str:
    """Minúsculas, sin acentos, solo letras y números, espacios simples."""
    t = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", t)).strip()


@dataclass(frozen=True)
class AlimentoFuente:
    """Composición por cada 100 g, tal como la reporta la fuente."""

    nombre: str
    kcal: float
    proteina: float
    grasa: float
    carbohidrato: float
    fuente: str  # "BAM" o "USDA <tipo> #<fdcId>"
