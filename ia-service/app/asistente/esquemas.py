"""Contrato de POST /v1/asistente/responder."""

from typing import Literal

from pydantic import BaseModel, Field


class Perfil(BaseModel):
    edad: int = Field(ge=18, le=100)
    sexo: Literal["femenino", "masculino", "no_indica"]
    peso_kg: float = Field(ge=30, le=300)
    estatura_cm: float = Field(ge=120, le=230)
    nivel_actividad: Literal["sedentario", "ligero", "moderado", "alto"]


class ComidaDelDia(BaseModel):
    descripcion: str = Field(min_length=1, max_length=200)
    kcal: float = Field(ge=0, le=5000)


class Contexto(BaseModel):
    perfil: Perfil | None = None
    comidas_hoy: list[ComidaDelDia] = Field(default_factory=list, max_length=20)


class Turno(BaseModel):
    rol: Literal["usuario", "asistente"]
    texto: str = Field(min_length=1, max_length=2000)


class Pregunta(BaseModel):
    mensaje: str = Field(min_length=1, max_length=1000)
    historial: list[Turno] = Field(default_factory=list, max_length=10, description="Últimos turnos, del más viejo")
    contexto: Contexto = Field(default_factory=Contexto)


class Respuesta(BaseModel):
    respuesta: str
    en_tema: bool = Field(description="False si la pregunta no era de alimentación o actividad y se redirigió")
    modelo: str
    latencia_ms: int
