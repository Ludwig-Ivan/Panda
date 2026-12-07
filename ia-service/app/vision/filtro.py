# app/vision/filtro.py
"""Filtro «¿es comida?» antes de estimar calorías.

El modelo de calorías siempre devuelve un número, aunque la foto sea de una persona o de un coche (no aprendió a decir
«no es comida»). Este filtro usa el SigLIP2 ORIGINAL de Google en modo zero-shot: compara la foto con frases como
«a photo of food» o «a photo of a person» y suma la probabilidad de las frases de comida. No usa el backbone afinado de
best.pt, porque al afinarlo perdió la alineación con el codificador de texto.

Se activa con IA_FILTRO_COMIDA=siglip (descarga ~1.5 GB de Hugging Face la primera vez). Apagado por defecto para que
la CI y los despliegues existentes no cambien.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from PIL import Image

PLANTILLA = "This is a photo of {}."
COMIDA = (
    "food",
    "a dish of food",
    "a plate of food",
    "a bowl of food",
    "a meal",
    "a dessert",
    "a drink",
    "fruit",
    "street food",
)
NO_COMIDA = (
    "a person",
    "a selfie",
    "people",
    "an animal",
    "a room",
    "a building",
    "a landscape",
    "a car",
    "a screen or a document",
    "an object",
    "an empty plate",
)


class Filtro(Protocol):
    def probabilidad_comida(self, imagen: Image.Image) -> float:
        """Probabilidad (0 a 1) de que la foto muestre comida o bebida."""
        ...


def _embedding(salida):
    """transformers 4.x devuelve el tensor; 5.x devuelve un objeto con pooler_output."""
    return salida if hasattr(salida, "norm") else salida.pooler_output


def sumar_comida(probs: Sequence[float], n_comida: int) -> float:
    """Suma las probabilidades de las primeras `n_comida` frases (las de comida). `probs` ya suma 1."""
    return float(sum(probs[:n_comida]))


@dataclass
class FiltroFijo:
    """Para pruebas: devuelve siempre la misma probabilidad."""

    probabilidad: float = 1.0

    def probabilidad_comida(self, imagen: Image.Image) -> float:
        return self.probabilidad


class FiltroSiglip:
    def __init__(self, modelo, procesador, dispositivo, frases: Sequence[str], n_comida: int):
        self.modelo, self.procesador, self.dispositivo = modelo, procesador, dispositivo
        self.n_comida = n_comida
        self._texto = self._codificar_texto(frases)

    @classmethod
    def cargar(cls, nombre_modelo: str, dispositivo: str) -> "FiltroSiglip":
        import torch
        from transformers import AutoModel, AutoProcessor

        if dispositivo == "auto":
            dispositivo = "cuda" if torch.cuda.is_available() else "cpu"
        dev = torch.device(dispositivo)
        modelo = AutoModel.from_pretrained(nombre_modelo).to(dev).eval()
        procesador = AutoProcessor.from_pretrained(nombre_modelo)
        frases = [PLANTILLA.format(f) for f in (*COMIDA, *NO_COMIDA)]
        return cls(modelo, procesador, dev, frases, len(COMIDA))

    def _codificar_texto(self, frases: Sequence[str]):
        """Las frases no cambian: se codifican una sola vez al arrancar."""
        import torch

        entrada = self.procesador(text=list(frases), padding="max_length", max_length=64, return_tensors="pt")
        with torch.inference_mode():
            t = _embedding(self.modelo.get_text_features(**{k: v.to(self.dispositivo) for k, v in entrada.items()}))
        return t / t.norm(dim=-1, keepdim=True)

    def probabilidad_comida(self, imagen: Image.Image) -> float:
        import torch

        entrada = self.procesador(images=imagen, return_tensors="pt")
        with torch.inference_mode():
            v = _embedding(self.modelo.get_image_features(pixel_values=entrada["pixel_values"].to(self.dispositivo)))
            v = v / v.norm(dim=-1, keepdim=True)
            logits = (v @ self._texto.T) * self.modelo.logit_scale.exp() + self.modelo.logit_bias
            probs = logits.softmax(dim=-1)[0].float().cpu().tolist()
        return sumar_comida(probs, self.n_comida)
