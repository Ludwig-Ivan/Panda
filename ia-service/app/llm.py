"""Clientes del modelo de lenguaje (Qwen3-4B-Instruct-2507) que usan el texto (HU-84) y el asistente (HU-63).

Tres variantes, elegidas con IA_LLM:
- `openai`: cualquier servidor con la API /v1/chat/completions (Ollama, vLLM, LM Studio). Es la opción recomendada
  para producir: el modelo corre en su propio proceso y este servicio no carga otros 8 GB en memoria.
- `transformers`: el mismo código de la celda 10B.3 del notebook; carga Qwen dentro del proceso (necesita GPU).
- `falso`: respuestas deterministas, sin red ni pesos. Lo usan la CI y el desarrollo sin GPU.

En ninguna variante se registra el texto del usuario (RNF-SG-11).
"""

import json
import re
from collections.abc import Callable
from typing import Protocol

import httpx

_THINK = re.compile(r"<think>.*?</think>", flags=re.S)


class ErrorLLM(RuntimeError):
    """El modelo de lenguaje no respondió (red, timeout, 5xx). Se traduce a 503."""


class ClienteLLM(Protocol):
    nombre: str

    def completar(self, sistema: str, usuario: str, max_tokens: int = 700) -> str: ...


def limpiar_respuesta(texto: str) -> str:
    """Quita el bloque de razonamiento <think>…</think> que Qwen3 agrega en modo thinking."""
    return _THINK.sub("", texto).strip()


class LLMOpenAI:
    """Servidor compatible con OpenAI. Ejemplo con Ollama: IA_LLM_URL=http://ollama:11434/v1."""

    def __init__(
        self,
        url: str,
        modelo: str,
        api_key: str | None = None,
        timeout_s: float = 60.0,
        cliente: httpx.Client | None = None,
        razonamiento: bool | None = None,
    ):
        self.url = url.rstrip("/")
        self.modelo = modelo
        self.nombre = modelo
        self.razonamiento = razonamiento
        cabeceras = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._cliente = cliente or httpx.Client(timeout=httpx.Timeout(timeout_s, connect=5.0), headers=cabeceras)

    def completar(self, sistema: str, usuario: str, max_tokens: int = 700) -> str:
        cuerpo = {
            "model": self.modelo,
            "messages": [{"role": "system", "content": sistema}, {"role": "user", "content": usuario}],
            "temperature": 0,  # equivale a do_sample=False del notebook: misma entrada, misma salida
            "max_tokens": max_tokens,
            "chat_template_kwargs": {"enable_thinking": False},  # vLLM; Ollama lo ignora
        }
        if self.razonamiento is not None:
            cuerpo["reasoning"] = {"enabled": self.razonamiento}
        try:
            r = self._cliente.post(f"{self.url}/chat/completions", json=cuerpo)
            r.raise_for_status()
            return limpiar_respuesta(r.json()["choices"][0]["message"]["content"] or "")
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
            raise ErrorLLM(f"El modelo de lenguaje no respondió: {type(exc).__name__}") from exc


class LLMTransformers:
    """Port de la celda 10B.3: Qwen3-4B con transformers dentro del proceso."""

    def __init__(self, modelo_id: str, dispositivo: str = "auto"):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self._torch = torch
        self.nombre = modelo_id
        self.tokenizer = AutoTokenizer.from_pretrained(modelo_id)
        dtype = torch.float16 if torch.cuda.is_available() else torch.float32
        mapa = "auto" if dispositivo == "auto" else dispositivo
        self.modelo = AutoModelForCausalLM.from_pretrained(modelo_id, dtype=dtype, device_map=mapa).eval()

    def completar(self, sistema: str, usuario: str, max_tokens: int = 700) -> str:
        mensajes = [{"role": "system", "content": sistema}, {"role": "user", "content": usuario}]
        texto = self.tokenizer.apply_chat_template(
            mensajes, tokenize=False, add_generation_prompt=True, enable_thinking=False
        )
        entrada = self.tokenizer([texto], return_tensors="pt").to(self.modelo.device)
        with self._torch.inference_mode():
            salida = self.modelo.generate(**entrada, max_new_tokens=max_tokens, do_sample=False)
        nuevos = salida[0][entrada.input_ids.shape[1] :]
        return limpiar_respuesta(self.tokenizer.decode(nuevos, skip_special_tokens=True))


# --- Modelo falso -------------------------------------------------------------------------------------------------
_CANTIDAD = re.compile(
    r"(\d+(?:[.,]\d+)?)\s*(g|gr|gramos|ml|mililitros)\s+(?:de\s+)?([^,;.]+?)(?=\s+(?:y|con)\s+\d|[,;.]|$)",
    flags=re.I,
)


def _extraccion_falsa(texto: str) -> str:
    """Reconoce «150 g de arroz» o «250 ml de jugo»: suficiente para desarrollo y pruebas sin GPU."""
    alimentos = []
    for cantidad, _unidad, nombre in _CANTIDAD.findall(texto):
        nombre = nombre.strip()
        alimentos.append(
            {
                "platillo": f"{cantidad} {_unidad} de {nombre}",
                "ingrediente": nombre,
                "ingrediente_en": nombre,
                "gramos": float(cantidad.replace(",", ".")),
                "gramos_estimados": False,
            }
        )
    return json.dumps({"alimentos": alimentos}, ensure_ascii=False)


_TEMAS = ("com", "calor", "kcal", "nutri", "aliment", "bebi", "agua", "activ", "ejerc", "camin", "proteina", "hola")


class LLMFalso:
    """Determinista. Por defecto: extrae «N g de X», elige la opción 1, clasifica el tema por palabras clave y
    responde un texto fijo en el asistente.

    En pruebas se le puede pasar `responder(sistema, usuario) -> str` para simular cualquier salida, incluidas las
    inválidas.
    """

    nombre = "falso"

    def __init__(self, responder: Callable[[str, str], str] | None = None):
        self._responder = responder
        self.llamadas: list[tuple[str, str]] = []

    def completar(self, sistema: str, usuario: str, max_tokens: int = 700) -> str:
        self.llamadas.append((sistema, usuario))
        if self._responder is not None:
            return self._responder(sistema, usuario)
        if '"alimentos"' in sistema:
            return _extraccion_falsa(usuario.rsplit("Texto:", 1)[-1].split("\nJSON:")[0])
        if '"opcion"' in sistema:
            return '{"opcion": 1}'
        if '"en_tema"' in sistema:
            en_tema = any(t in usuario.lower() for t in _TEMAS)
            return json.dumps({"en_tema": en_tema})
        return "Respuesta de prueba del asistente."
