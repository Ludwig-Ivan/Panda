"""Extracción de ingredientes y gramos con Qwen, validada con Pydantic (T-216).

Los prompts son los de la celda 10B.4 del notebook. Si la salida no es un JSON válido se reintenta una vez con un
recordatorio; si vuelve a fallar se responde 422 (el usuario puede reformular su descripción).
"""

import json
import re
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from ..errores import TextoNoInterpretable
from ..llm import ClienteLLM

SISTEMA_EXTRACCION = """Eres un nutriólogo mexicano. Del texto del usuario extrae TODO lo que comió o bebió.
Responde SOLO con JSON, sin explicaciones, con esta forma exacta:
{"alimentos": [{"platillo": "...", "ingrediente": "...", "ingrediente_en": "...", "gramos": 0, "gramos_estimados": true}]}

Reglas:
- "platillo": lo que escribió el usuario (ej. "2 tacos al pastor").
- Si es un platillo preparado (tacos, enchiladas, torta, pozole, etc.), descomponlo en sus ingredientes
  principales, una entrada por ingrediente, con el mismo "platillo".
- Si es un alimento simple (manzana, arroz, refresco), una sola entrada.
- "ingrediente": nombre genérico en español, singular, sin marca, indicando si es cocido/crudo/frito cuando importe.
- "ingrediente_en": el mismo ingrediente en inglés, como aparecería en la base USDA (ej. "rice, white, cooked").
- "gramos": gramos TOTALES de ese ingrediente (multiplica por la cantidad de piezas).
  Si el usuario da gramos o ml, úsalos (1 ml de bebida ≈ 1 g) y pon "gramos_estimados": false.
  Si no, estima una porción típica en México y pon "gramos_estimados": true.
- No incluyas agua natural."""

EJEMPLO_USUARIO = "150 g de arroz blanco cocido y 250 ml de jugo de naranja"
EJEMPLO_RESPUESTA = json.dumps(
    {
        "alimentos": [
            {
                "platillo": "150 g de arroz blanco cocido",
                "ingrediente": "arroz blanco cocido",
                "ingrediente_en": "rice, white, cooked",
                "gramos": 150,
                "gramos_estimados": False,
            },
            {
                "platillo": "250 ml de jugo de naranja",
                "ingrediente": "jugo de naranja",
                "ingrediente_en": "orange juice, raw",
                "gramos": 250,
                "gramos_estimados": False,
            },
        ]
    },
    ensure_ascii=False,
)
RECORDATORIO = "\n\nTu respuesta anterior no era un JSON válido. Responde ÚNICAMENTE con el JSON pedido."
MAX_INGREDIENTES = 20


class IngredienteExtraido(BaseModel):
    platillo: str = Field(min_length=1, max_length=120)
    ingrediente: str = Field(min_length=1, max_length=80)
    ingrediente_en: str = Field(min_length=1, max_length=120)
    gramos: float = Field(gt=0, le=3000)
    gramos_estimados: bool = True


def extraer_json(texto: str) -> Any | None:
    """Toma el primer bloque JSON de la respuesta del modelo (igual que el notebook)."""
    texto = re.sub(r"```(?:json)?", "", texto)
    for abre, cierra in (("{", "}"), ("[", "]")):
        i, j = texto.find(abre), texto.rfind(cierra)
        if i != -1 and j > i:
            try:
                return json.loads(texto[i : j + 1])
            except json.JSONDecodeError:
                continue
    return None


def _validar(datos: Any) -> list[IngredienteExtraido] | None:
    """Devuelve los ingredientes válidos o None si la forma general no es la pedida.

    Un ingrediente individual inválido (por ejemplo gramos = 0) se descarta, como en el notebook; si no queda
    ninguno, la extracción cuenta como fallida.
    """
    items = datos.get("alimentos") if isinstance(datos, dict) else datos
    if not isinstance(items, list):
        return None
    validos = []
    for item in items[:MAX_INGREDIENTES]:
        if not isinstance(item, dict):
            continue
        item = dict(item)
        if not item.get("ingrediente_en"):
            item["ingrediente_en"] = item.get("ingrediente")
        item.setdefault("platillo", item.get("ingrediente"))
        try:
            validos.append(IngredienteExtraido.model_validate(item))
        except ValidationError:
            continue
    return validos or None


def extraer_ingredientes(llm: ClienteLLM, texto: str) -> list[IngredienteExtraido]:
    usuario = f"Ejemplo:\nTexto: {EJEMPLO_USUARIO}\nJSON: {EJEMPLO_RESPUESTA}\n\nAhora:\nTexto: {texto}\nJSON:"
    for intento in range(2):
        respuesta = llm.completar(SISTEMA_EXTRACCION, usuario + (RECORDATORIO if intento else ""))
        ingredientes = _validar(extraer_json(respuesta))
        if ingredientes:
            return ingredientes
    raise TextoNoInterpretable()
