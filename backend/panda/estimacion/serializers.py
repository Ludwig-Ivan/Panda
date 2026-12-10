"""Entradas y salidas de los endpoints que usan el servicio de IA (HU-86, HU-63)."""

from drf_spectacular.utils import extend_schema_serializer
from rest_framework import serializers

from panda.comidas.models import Comida, ComidaItem


class TextoEntradaSerializer(serializers.Serializer):
    texto = serializers.CharField(min_length=3, max_length=500)
    consumida_at = serializers.DateTimeField(required=False)


@extend_schema_serializer(component_name="ComidaItemDesdeTexto")
class ComidaItemSerializer(serializers.ModelSerializer):
    requiere_revision = serializers.BooleanField(read_only=True)

    class Meta:
        model = ComidaItem
        fields = [
            "id",
            "nombre",
            "porcion_g",
            "kcal_100g",
            "kcal",
            "kcal_min",
            "kcal_max",
            "confianza",
            "origen",
            "fuente_kcal",
            "requiere_revision",
        ]


@extend_schema_serializer(component_name="ComidaDesdeTexto")
class ComidaSerializer(serializers.ModelSerializer):
    items = ComidaItemSerializer(many=True, read_only=True)

    class Meta:
        model = Comida
        fields = ["id", "estado", "origen", "consumida_at", "kcal_total", "kcal_min", "kcal_max", "items"]


class NoEncontradoSerializer(serializers.Serializer):
    ingrediente = serializers.CharField()
    gramos = serializers.FloatField()
    motivo = serializers.CharField()


class FuenteAlimentoSerializer(serializers.Serializer):
    ingrediente = serializers.CharField()
    coincidencia = serializers.CharField()
    fuente = serializers.CharField(help_text='"BAM" o "USDA <tipo> #<fdcId>"')
    porcion = serializers.CharField(help_text="indicada o estimada")


class AlimentoTextoSerializer(serializers.Serializer):
    """Lo que el agente entendió de cada alimento y sus nutrientes ya calculados por la fuente."""

    platillo = serializers.CharField(help_text="Cómo lo escribió la persona")
    ingrediente = serializers.CharField()
    gramos = serializers.FloatField()
    porcion = serializers.CharField(help_text="indicada o estimada")
    coincidencia = serializers.CharField(help_text="Nombre del alimento en la base de composición")
    fuente = serializers.CharField(help_text='"BAM" o "USDA <tipo> #<fdcId>"')
    kcal = serializers.FloatField()
    proteina = serializers.FloatField()
    grasa = serializers.FloatField()
    carbohidrato = serializers.FloatField()


class TotalesTextoSerializer(serializers.Serializer):
    calorias = serializers.FloatField()
    masa = serializers.FloatField()
    grasa = serializers.FloatField()
    carbohidrato = serializers.FloatField()
    proteina = serializers.FloatField()


class ComidaTextoSerializer(serializers.Serializer):
    """Solo para documentar POST /comidas/texto en OpenAPI."""

    comida = ComidaSerializer()
    alimentos = AlimentoTextoSerializer(many=True)
    totales = TotalesTextoSerializer()
    fuentes = FuenteAlimentoSerializer(many=True)
    no_encontrados = NoEncontradoSerializer(many=True)
    avisos = serializers.ListField(child=serializers.CharField())


class CalculoActividadEntradaSerializer(serializers.Serializer):
    kcal = serializers.FloatField(min_value=1, max_value=5000)
    codigo = serializers.CharField(max_length=10)
    neto = serializers.BooleanField(default=True)


class TurnoSerializer(serializers.Serializer):
    rol = serializers.ChoiceField(choices=["usuario", "asistente"])
    texto = serializers.CharField(max_length=2000)


class PreguntaSerializer(serializers.Serializer):
    mensaje = serializers.CharField(max_length=1000)
    historial = serializers.ListField(child=TurnoSerializer(), required=False, max_length=10)


class RespuestaAsistenteSerializer(serializers.Serializer):
    respuesta = serializers.CharField()
    en_tema = serializers.BooleanField()
