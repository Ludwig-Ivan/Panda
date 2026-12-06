"""Composición nutricional de una descripción (port de `analizar_texto` del notebook, sin pandas)."""

from ..errores import AlimentosNoEncontrados
from ..llm import ClienteLLM
from .bam import BAM
from .busqueda import Buscador
from .esquemas import AlimentoEstimado, NoEncontrado, Totales
from .extraccion import extraer_ingredientes

AVISO_GENERAL = "Las calorías son una estimación aproximada a partir de la descripción."
AVISO_PROFESIONAL = "Panda no sustituye la orientación de un profesional de la salud o la nutrición."
AVISO_PORCIONES = "Algunas porciones son estimadas. Para más precisión escribe las cantidades (ej. «200 g de arroz»)."


def _no_sumados(nombres: list[str]) -> str:
    return "No encontré y no se sumaron: " + ", ".join(nombres) + "."


def estimar(llm: ClienteLLM, bam: BAM, usda, texto: str) -> dict:
    ingredientes = extraer_ingredientes(llm, texto)
    buscador = Buscador(llm, bam, usda)

    alimentos: list[AlimentoEstimado] = []
    no_encontrados: list[NoEncontrado] = []
    for ing in ingredientes:
        resultado = buscador.encontrar(ing.ingrediente, ing.ingrediente_en)
        if resultado.alimento is None:
            no_encontrados.append(
                NoEncontrado(ingrediente=ing.ingrediente, gramos=round(ing.gramos), motivo=resultado.motivo)
            )
            continue
        a, f = resultado.alimento, ing.gramos / 100.0  # las fuentes dan valores por 100 g
        alimentos.append(
            AlimentoEstimado(
                platillo=ing.platillo,
                ingrediente=ing.ingrediente,
                gramos=round(ing.gramos),
                porcion="estimada" if ing.gramos_estimados else "indicada",
                coincidencia=a.nombre,
                fuente=a.fuente,
                kcal=round(a.kcal * f, 1),
                proteina=round(a.proteina * f, 1),
                grasa=round(a.grasa * f, 1),
                carbohidrato=round(a.carbohidrato * f, 1),
            )
        )

    if not alimentos:
        raise AlimentosNoEncontrados(details=[n.model_dump() for n in no_encontrados])

    totales = Totales(
        calorias=round(sum(a.kcal for a in alimentos), 1),
        masa=round(sum(a.gramos for a in alimentos), 1),
        grasa=round(sum(a.grasa for a in alimentos), 1),
        carbohidrato=round(sum(a.carbohidrato for a in alimentos), 1),
        proteina=round(sum(a.proteina for a in alimentos), 1),
    )
    avisos = [AVISO_GENERAL, AVISO_PROFESIONAL]
    if any(a.porcion == "estimada" for a in alimentos):
        avisos.append(AVISO_PORCIONES)
    if no_encontrados:
        avisos.append(_no_sumados([n.ingrediente for n in no_encontrados]))
    return {"alimentos": alimentos, "no_encontrados": no_encontrados, "totales": totales, "avisos": avisos}
