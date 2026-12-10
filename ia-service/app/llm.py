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
# El modelo falso no razona: parte la descripción en alimentos y, si no hay gramos explícitos, usa una
# porción típica. Sirve para desarrollo y pruebas sin GPU; el modelo real (Qwen) hace la extracción de verdad.
_NUMEROS = {
    "un": 1,
    "una": 1,
    "uno": 1,
    "dos": 2,
    "tres": 3,
    "cuatro": 4,
    "cinco": 5,
    "seis": 6,
    "siete": 7,
    "ocho": 8,
    "nueve": 9,
    "diez": 10,
    "once": 11,
    "doce": 12,
    "quince": 15,
}
_SEPARADOR = re.compile(r"\s*(?:,|;|\+| y | más | and )\s*", flags=re.I)
_EXPLICITO = re.compile(r"(\d+(?:[.,]\d+)?)\s*(g|gr|gramos|ml|mililitros)\b\s*(?:de\s+)?(.+)", flags=re.I)
_CANTIDAD = re.compile(
    r"(\d+(?:[.,]\d+)?|un|una|uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|quince)\s+"
    r"(?:de\s+)?(.+)",
    flags=re.I,
)
_MEDIDA = re.compile(
    r"^(?:el|la|los|las)?\s*"
    r"(vaso|plato|taza|pieza|rebanada|porci[oó]n|pocillo|taz[oó]n|copa|botella|lata|orden|agua)\s+"
    r"(?:de\s+)?",
    flags=re.I,
)
# Gramos de una porción casera cuando la persona dice «un vaso», «un plato»…
_GRAMOS_MEDIDA = {
    "vaso": 250,
    "plato": 400,
    "taza": 250,
    "pieza": 150,
    "rebanada": 40,
    "porción": 150,
    "porcion": 150,
    "pocillo": 250,
    "tazón": 350,
    "tazon": 350,
    "copa": 150,
    "botella": 600,
    "lata": 355,
    "orden": 200,
    "agua": 300,
}
_GRAMOS_POR_TIPO = (
    (re.compile(r"taco", re.I), 120),
    (re.compile(r"burrito|torta|tamal|tlayuda", re.I), 200),
    (re.compile(r"quesadilla|enchilada", re.I), 150),
    (re.compile(r"tortilla", re.I), 30),
    (re.compile(r"huevo", re.I), 50),
    (re.compile(r"refresco|coca|soda|jugo|licuado|leche|agua|caf[eé]|bebida", re.I), 355),
    (re.compile(r"manzana|pl[aá]tano|naranja|mango|pera|durazno|fruta", re.I), 150),
    (re.compile(r"pan|bolillo|tostada", re.I), 50),
    (re.compile(r"arroz|pasta|frijol|lenteja|garbanzo", re.I), 150),
)
_GRAMOS_DEFECTO = 100


def _gramos_tipicos(nombre: str) -> float:
    for patron, gramos in _GRAMOS_POR_TIPO:
        if patron.search(nombre):
            return float(gramos)
    return float(_GRAMOS_DEFECTO)


def _separar_medida(nombre: str) -> tuple[float | None, str]:
    """Separa «plato de pozole» en (gramos de un plato, «pozole»)."""
    limpio = nombre.strip(" .")
    encontrada = _MEDIDA.match(limpio)
    if not encontrada:
        return None, limpio
    return _GRAMOS_MEDIDA.get(encontrada.group(1).lower()), limpio[encontrada.end() :].strip(" .")


def _extraccion_falsa(texto: str) -> str:
    """Reconoce «150 g de arroz» o «2 tacos de pollo y una cocacola»: suficiente para desarrollo y pruebas sin GPU."""
    alimentos = []
    for trozo in _SEPARADOR.split(texto):
        trozo = trozo.strip(" .")
        if not trozo:
            continue
        explicito = _EXPLICITO.fullmatch(trozo)
        if explicito:
            cantidad, unidad, nombre = explicito.groups()
            _, nombre = _separar_medida(nombre)
            if not nombre:
                continue
            alimentos.append(
                {
                    "platillo": f"{cantidad} {unidad} de {nombre}",
                    "ingrediente": nombre,
                    "ingrediente_en": nombre,
                    "gramos": float(cantidad.replace(",", ".")),
                    "gramos_estimados": False,
                }
            )
            continue
        con_cantidad = _CANTIDAD.fullmatch(trozo)
        if con_cantidad:
            cantidad, nombre = con_cantidad.groups()
            gramos_medida, nombre = _separar_medida(nombre)
            if not nombre:
                continue
            n = float(cantidad.replace(",", ".")) if cantidad[0].isdigit() else _NUMEROS[cantidad.lower()]
            gramos = n * (gramos_medida or _gramos_tipicos(nombre))
        else:
            gramos_medida, nombre = _separar_medida(trozo)
            if not nombre:
                continue
            # Sin cantidad ni medida expl?cita solo aceptamos nombres que parezcan alimento
            # (evita convertir saludos/frases en "alimentos" y romper TEXT_NOT_UNDERSTOOD).
            parece_alimento = gramos_medida is not None or any(p.search(nombre) for p, _ in _GRAMOS_POR_TIPO)
            if not parece_alimento:
                continue
            gramos = gramos_medida or _gramos_tipicos(nombre)
        alimentos.append(
            {
                "platillo": trozo,
                "ingrediente": nombre,
                "ingrediente_en": nombre,
                "gramos": gramos,
                "gramos_estimados": True,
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
