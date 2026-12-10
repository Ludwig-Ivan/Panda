# panda/dominio/recomendacion.py
from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from .calorias import redondear

FORMULA_VERSION = "met-neto-v2"  # v2: K según la edad y MET de adultos mayores (igual que ia-service)

K_ADULTOS = 3.5  # ml O2/kg/min de 1 MET (menores de 60 años)
K_MAYORES = 2.7  # 1 MET medido en adultos de 60 años o más (Compendio de adultos mayores 2024)
EDAD_ADULTO_MAYOR = 60


class Intensidad(StrEnum):
    LIGERA = "ligera"
    MODERADA = "moderada"
    VIGOROSA = "vigorosa"


class NivelActividad(StrEnum):
    SEDENTARIO = "sedentario"
    LIGERO = "ligero"
    MODERADO = "moderado"
    ALTO = "alto"


INTENSIDADES_PERMITIDAS: dict[NivelActividad, frozenset[Intensidad]] = {
    NivelActividad.SEDENTARIO: frozenset({Intensidad.LIGERA, Intensidad.MODERADA}),
    NivelActividad.LIGERO: frozenset({Intensidad.LIGERA, Intensidad.MODERADA}),
    NivelActividad.MODERADO: frozenset(Intensidad),
    NivelActividad.ALTO: frozenset(Intensidad),
}


@dataclass(frozen=True)
class ActividadCatalogo:
    id: int
    nombre: str
    met: float
    intensidad: Intensidad
    met_60: float | None = None  # MET del compendio de adultos mayores; None = usar met


@dataclass(frozen=True)
class ParametrosRecomendacion:
    max_continua_min: int = 90
    sesion_fraccion_min: int = 45
    max_total_min: int = 180
    max_actividades: int = 5
    minimo_deseado: int = 3


@dataclass(frozen=True)
class ActividadRecomendada:
    actividad: ActividadCatalogo
    duracion_min: int
    sesiones: int
    kcal_estimadas: int
    es_preferida: bool


@dataclass(frozen=True)
class Recomendacion:
    kcal_objetivo: int
    peso_kg: float
    formula_version: str
    actividades: tuple[ActividadRecomendada, ...]
    mensaje: str
    edad: int | None = None


class _ConSesiones(Protocol):
    @property
    def sesiones(self) -> int: ...  # property: acepta dataclasses frozen


def es_adulto_mayor(edad: int | None) -> bool:
    return edad is not None and edad >= EDAD_ADULTO_MAYOR


def factor_k(edad: int | None) -> float:
    """K de la fórmula: 3.5 para menores de 60 años y 2.7 para 60 o más. Sin edad se usa el de adultos."""
    return K_MAYORES if es_adulto_mayor(edad) else K_ADULTOS


def met_para(actividad: ActividadCatalogo, edad: int | None) -> float:
    """MET que corresponde a la edad: el de adultos mayores si existe y la persona tiene 60 años o más."""
    if es_adulto_mayor(edad) and actividad.met_60 is not None:
        return actividad.met_60
    return actividad.met


def kcal_por_minuto(met: float, peso_kg: float, edad: int | None = None) -> float:
    """kcal/min = (MET − 1) × K × peso / 200 (MET neto, misma fórmula que ia-service/app/actividad/calculo.py)."""
    if met <= 1:
        raise ValueError("El MET debe ser mayor que 1 para el cálculo neto")
    if peso_kg <= 0:
        raise ValueError("El peso debe ser positivo")
    return (met - 1) * factor_k(edad) * peso_kg / 200


def _multiplo_de_5(minutos: float) -> int:
    return max(5, math.ceil(round(minutos / 5, 6)) * 5)


def planificar(kcal: float, kpm: float, p: ParametrosRecomendacion) -> tuple[int, int] | None:
    """Devuelve (duración total, sesiones) o None si la actividad no es viable."""
    duracion = _multiplo_de_5(kcal / kpm)
    if duracion > p.max_total_min:
        return None
    sesiones = 1
    if duracion > p.max_continua_min:
        sesiones = math.ceil(duracion / p.sesion_fraccion_min)
        duracion = _multiplo_de_5(duracion / sesiones) * sesiones
        if duracion > p.max_total_min:
            return None
    return duracion, sesiones


def mensaje_para(actividades: Sequence[_ConSesiones], p: ParametrosRecomendacion | None = None) -> str:
    if p is None:
        p = ParametrosRecomendacion()

    """Texto neutral, sin culpa ni obligación (RN-04, RI-U-09)."""
    if not actividades:
        return "Hoy no encontramos actividades que encajen con tu perfil. Cualquier movimiento ligero suma."
    partes = ["Puedes elegir la opción que mejor se acomode a tu día."]
    if len(actividades) < p.minimo_deseado:
        partes.append("Encontramos pocas opciones adecuadas para tu perfil; cualquier movimiento suma.")
    if any(a.sesiones > 1 for a in actividades):
        partes.append("Las sesiones pueden repartirse en varios momentos.")
    return " ".join(partes)


def recomendar(
    kcal_objetivo: int,
    peso_kg: float,
    nivel: NivelActividad,
    catalogo: Iterable[ActividadCatalogo],
    preferidas: set[int],
    p: ParametrosRecomendacion | None = None,
    edad: int | None = None,
) -> Recomendacion:
    if p is None:
        p = ParametrosRecomendacion()

    actividades: list[ActividadRecomendada] = []
    if kcal_objetivo > 0:
        permitidas = INTENSIDADES_PERMITIDAS[nivel]
        # Primero las favoritas; después, las que gastan más kcal por minuto.
        # Así no se ofrecen duraciones desproporcionadas cuando existe una opción
        # igual de válida (la intensidad ya está limitada por el nivel del perfil).
        candidatas = sorted(
            (a for a in catalogo if a.intensidad in permitidas),
            key=lambda a: (a.id not in preferidas, -met_para(a, edad), a.nombre),
        )
        for actividad in candidatas:
            kpm = kcal_por_minuto(met_para(actividad, edad), peso_kg, edad)
            plan = planificar(kcal_objetivo, kpm, p)
            if plan is None:
                continue
            duracion, sesiones = plan
            actividades.append(
                ActividadRecomendada(
                    actividad, duracion, sesiones, redondear(duracion * kpm), actividad.id in preferidas
                )
            )
            if len(actividades) == p.max_actividades:
                break
    return Recomendacion(
        kcal_objetivo, peso_kg, FORMULA_VERSION, tuple(actividades), mensaje_para(actividades, p), edad
    )
