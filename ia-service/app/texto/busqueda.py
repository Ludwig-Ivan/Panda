"""Coincidencia de cada ingrediente con la BAM o USDA (T-217, port de `encontrar_alimento` del notebook).

La BAM va primero porque tiene alimentos mexicanos. Qwen solo ELIGE una opción numerada de candidatos reales (o 0 si
ninguna es el mismo alimento): los valores nutrimentales siempre salen de la fuente, nunca del modelo.
"""

from dataclasses import dataclass

from ..llm import ClienteLLM
from .bam import BAM
from .extraccion import extraer_json
from .fuentes import AlimentoFuente
from .usda import FuenteNoDisponible

SISTEMA_ELEGIR = """Eres un experto en bases de datos de composición de alimentos.
Te doy un ingrediente y opciones numeradas de una base de datos. Elige la opción que sea el MISMO alimento
(misma preparación: crudo/cocido/frito, entero/descremado, etc.).
Responde SOLO JSON: {"opcion": n}. Usa 0 si ninguna corresponde."""

SIN_COINCIDENCIA = "sin_coincidencia"
FUENTE_NO_DISPONIBLE = "fuente_no_disponible"


@dataclass(frozen=True)
class Resultado:
    alimento: AlimentoFuente | None
    motivo: str | None = None  # por qué no se encontró


def elegir_con_llm(llm: ClienteLLM, ingrediente: str, ingrediente_en: str, opciones: list[str]) -> int:
    lista = "\n".join(f"{i}. {o}" for i, o in enumerate(opciones, 1))
    usuario = f"Ingrediente: {ingrediente} (en inglés: {ingrediente_en})\nOpciones:\n{lista}\nJSON:"
    respuesta = extraer_json(llm.completar(SISTEMA_ELEGIR, usuario, max_tokens=30))
    try:
        n = int((respuesta or {}).get("opcion", 0)) if isinstance(respuesta, dict) else 0
    except (TypeError, ValueError):
        n = 0
    return n if 1 <= n <= len(opciones) else 0


class Buscador:
    def __init__(self, llm: ClienteLLM, bam: BAM, usda):
        self.llm, self.bam, self.usda = llm, bam, usda

    def encontrar(self, ingrediente: str, ingrediente_en: str) -> Resultado:
        candidatos = self.bam.candidatos(ingrediente)
        if candidatos:
            n = elegir_con_llm(self.llm, ingrediente, ingrediente_en, [c.nombre for c in candidatos])
            if n:
                return Resultado(candidatos[n - 1])
        try:
            candidatos = self.usda.buscar(ingrediente_en)
        except FuenteNoDisponible:
            return Resultado(None, FUENTE_NO_DISPONIBLE)
        if candidatos:
            n = elegir_con_llm(self.llm, ingrediente, ingrediente_en, [c.nombre for c in candidatos])
            if n:
                return Resultado(candidatos[n - 1])
        return Resultado(None, SIN_COINCIDENCIA)
