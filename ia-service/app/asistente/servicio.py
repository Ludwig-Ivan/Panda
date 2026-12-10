"""Conversación con contexto del perfil y las comidas del día (T-152) y filtro de temas (T-153).

Dos pasos:
  1. Clasificación: el LLM responde {"en_tema": true|false}. Si la pregunta no es de alimentación, nutrición o
     actividad física, se responde un texto fijo de redirección SIN generar nada más (T-153). Si la clasificación
     no se puede leer, se considera fuera de tema: ante la duda, no se responde.
  2. Respuesta: con reglas del producto en el prompt de sistema (RN-01 a RN-03: nunca sugerir comer menos ni
     compensar con restricción; no diagnosticar; remitir a un profesional).
"""

from ..llm import ClienteLLM
from ..texto.extraccion import extraer_json
from .esquemas import Contexto, Pregunta

SISTEMA_CLASIFICAR = """Clasificas preguntas para el asistente de una app de alimentación y actividad física.
Una pregunta está EN TEMA si trata de comida, bebidas, nutrición, calorías, hábitos de alimentación, hidratación,
actividad física, ejercicio, o de los datos de la propia persona en la app (perfil, comidas del día).
Saludos y agradecimientos también están en tema. Todo lo demás está fuera de tema.
Responde SOLO JSON: {"en_tema": true} o {"en_tema": false}."""

SISTEMA_RESPONDER = """Eres el asistente de Panda, una app mexicana que estima calorías y sugiere actividad física.
Respondes en español, con calidez, en 2 a 5 frases claras.

Reglas que nunca rompes:
- Solo hablas de alimentación, nutrición y actividad física.
- Nunca recomiendas comer menos, saltarse comidas, hacer ayuno ni "compensar" lo que se comió con restricción.
  Si preguntan cómo bajar de peso rápido, explicas que eso lo debe orientar un profesional de la salud.
- Las calorías de Panda son estimaciones aproximadas; dilo si la persona las toma como exactas.
- No diagnosticas enfermedades ni indicas medicamentos o suplementos. Ante síntomas, dolor, embarazo, enfermedades,
  o señales de una relación difícil con la comida, sugieres con amabilidad hablar con un profesional de la salud.
- Usa SOLO los datos de la persona que vienen abajo. No inventes comidas que no aparecen."""

REDIRECCION = (
    "Solo puedo ayudarte con temas de alimentación, nutrición y actividad física. "
    "¿Quieres preguntarme algo sobre lo que comiste hoy o sobre qué actividad te conviene?"
)


def describir_contexto(contexto: Contexto) -> str:
    lineas = ["Datos de la persona:"]
    p = contexto.perfil
    if p is None:
        lineas.append("- Aún no captura su perfil.")
    else:
        lineas.append(
            f"- {p.edad} años, sexo {p.sexo.replace('_', ' ')}, {p.peso_kg:g} kg, {p.estatura_cm:g} cm, "
            f"nivel de actividad {p.nivel_actividad}."
        )
    if contexto.comidas_hoy:
        total = sum(c.kcal for c in contexto.comidas_hoy)
        lineas.append(f"- Comidas registradas hoy ({total:.0f} kcal en total, estimadas):")
        lineas += [f"  · {c.descripcion}: {c.kcal:.0f} kcal" for c in contexto.comidas_hoy]
    else:
        lineas.append("- Hoy no ha registrado comidas.")
    return "\n".join(lineas)


def esta_en_tema(llm: ClienteLLM, mensaje: str) -> bool:
    datos = extraer_json(llm.completar(SISTEMA_CLASIFICAR, f"Pregunta: {mensaje}\nJSON:", max_tokens=80))
    return isinstance(datos, dict) and datos.get("en_tema") is True


def responder(llm: ClienteLLM, pregunta: Pregunta) -> tuple[str, bool]:
    if not esta_en_tema(llm, pregunta.mensaje):
        return REDIRECCION, False
    conversacion = "\n".join(
        f"{'Persona' if t.rol == 'usuario' else 'Asistente'}: {t.texto}" for t in pregunta.historial
    )
    usuario = describir_contexto(pregunta.contexto)
    if conversacion:
        usuario += f"\n\nConversación anterior:\n{conversacion}"
    usuario += f"\n\nPersona: {pregunta.mensaje}\nAsistente:"
    texto = llm.completar(SISTEMA_RESPONDER, usuario, max_tokens=400).strip()
    return (texto or REDIRECCION), True
