"""Contrato de POST /v1/texto/estimar (T-218)."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class EntradaTexto(BaseModel):
    texto: str = Field(min_length=3, max_length=500, description="Lo que comió la persona, en sus palabras")

    @field_validator("texto")
    @classmethod
    def _sin_espacios_sobrantes(cls, valor: str) -> str:
        valor = " ".join(valor.split())
        if len(valor) < 3:
            raise ValueError("Describe lo que comiste con al menos 3 caracteres.")
        return valor


class AlimentoEstimado(BaseModel):
    platillo: str = Field(description="Cómo lo escribió el usuario")
    ingrediente: str
    gramos: float
    porcion: Literal["indicada", "estimada"] = Field(description="Si los gramos los dio el usuario o el modelo")
    coincidencia: str = Field(description="Nombre del alimento en la fuente")
    fuente: str = Field(description='"BAM" o "USDA <tipo> #<fdcId>"')
    kcal: float
    proteina: float
    grasa: float
    carbohidrato: float


class NoEncontrado(BaseModel):
    ingrediente: str
    gramos: float
    motivo: Literal["sin_coincidencia", "fuente_no_disponible"]


class Totales(BaseModel):
    calorias: float
    masa: float
    grasa: float
    carbohidrato: float
    proteina: float


class RespuestaTexto(BaseModel):
    modelo: str = Field(description="Modelo de lenguaje que extrajo los ingredientes")
    alimentos: list[AlimentoEstimado]
    no_encontrados: list[NoEncontrado] = Field(description="Se reportan y NO se suman (no se inventan valores)")
    totales: Totales
    avisos: list[str]
    latencia_ms: int
