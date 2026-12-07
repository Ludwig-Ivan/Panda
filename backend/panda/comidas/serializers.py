from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist
from django.utils import timezone
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from panda.dominio.recomendacion import mensaje_para
from panda.recomendacion.models import Recomendacion, RecomendacionItem
from panda.recomendacion.services import parametros

from .models import Comida, ComidaItem, Correccion, EstadoComida


def _recomendacion(comida) -> Recomendacion | None:
    try:
        return comida.recomendacion
    except ObjectDoesNotExist:
        return None


def validar_no_futura(valor):
    if valor and valor > timezone.now() + timedelta(minutes=5):
        raise serializers.ValidationError("La fecha de consumo no puede estar en el futuro.", code="future")
    return valor


class RangoKcalSerializer(serializers.Serializer):
    total = serializers.IntegerField()
    min = serializers.IntegerField()
    max = serializers.IntegerField()


# --- Salida -----------------------------------------------------------------


class ComidaItemSerializer(serializers.ModelSerializer):
    alimento_id = serializers.IntegerField(allow_null=True)
    porcion_g = serializers.FloatField()
    confianza = serializers.FloatField(allow_null=True)
    requiere_revision = serializers.BooleanField()

    class Meta:
        model = ComidaItem
        fields = [
            "id",
            "alimento_id",
            "nombre",
            "porcion_g",
            "kcal",
            "kcal_min",
            "kcal_max",
            "confianza",
            "origen",
            "fuente_kcal",
            "requiere_revision",
        ]
        read_only_fields = fields


class ActividadRecomendadaSerializer(serializers.ModelSerializer):
    actividad_id = serializers.IntegerField()
    nombre = serializers.CharField(source="actividad.nombre")
    met = serializers.FloatField(source="actividad.met")
    intensidad = serializers.CharField(source="actividad.intensidad")

    class Meta:
        model = RecomendacionItem
        fields = [
            "actividad_id",
            "nombre",
            "met",
            "intensidad",
            "duracion_min",
            "sesiones",
            "kcal_estimadas",
            "es_preferida",
        ]


class RecomendacionSerializer(serializers.ModelSerializer):
    peso_kg_usado = serializers.FloatField()
    actividades = ActividadRecomendadaSerializer(source="items", many=True)
    mensaje = serializers.SerializerMethodField()

    class Meta:
        model = Recomendacion
        fields = ["kcal_objetivo", "peso_kg_usado", "formula_version", "actividades", "mensaje"]

    def get_mensaje(self, obj) -> str:
        return mensaje_para(list(obj.items.all()), parametros())


class ComidaSerializer(serializers.ModelSerializer):
    foto_url = serializers.SerializerMethodField()
    foto_guardada = serializers.SerializerMethodField()
    kcal = serializers.SerializerMethodField()
    items = ComidaItemSerializer(many=True)
    recomendacion = serializers.SerializerMethodField()
    avisos = serializers.SerializerMethodField()

    class Meta:
        model = Comida
        fields = [
            "id",
            "estado",
            "origen",
            "consumida_at",
            "foto_url",
            "foto_guardada",
            "kcal",
            "items",
            "recomendacion",
            "avisos",
            "created_at",
            "updated_at",
        ]

    def get_foto_url(self, obj) -> str | None:
        return f"/api/v1/comidas/{obj.id}/foto" if obj.foto else None

    def get_foto_guardada(self, obj) -> bool:
        return bool(obj.foto)

    @extend_schema_field(RangoKcalSerializer)
    def get_kcal(self, obj):
        return {"total": obj.kcal_total, "min": obj.kcal_min, "max": obj.kcal_max}

    @extend_schema_field(RecomendacionSerializer(allow_null=True))
    def get_recomendacion(self, obj):
        reco = _recomendacion(obj)
        return RecomendacionSerializer(reco).data if reco else None

    def get_avisos(self, obj) -> list[str]:
        return settings.PANDA["AVISOS"]


class ComidaResumenSerializer(serializers.ModelSerializer):
    tiene_foto = serializers.SerializerMethodField()
    kcal = serializers.SerializerMethodField()
    resumen_alimentos = serializers.SerializerMethodField()
    actividad_principal = serializers.SerializerMethodField()

    class Meta:
        model = Comida
        fields = [
            "id",
            "estado",
            "origen",
            "consumida_at",
            "tiene_foto",
            "kcal",
            "resumen_alimentos",
            "actividad_principal",
        ]

    def get_tiene_foto(self, obj) -> bool:
        return bool(obj.foto)

    @extend_schema_field(RangoKcalSerializer)
    def get_kcal(self, obj):
        return {"total": obj.kcal_total, "min": obj.kcal_min, "max": obj.kcal_max}

    def get_resumen_alimentos(self, obj) -> list[str]:
        return [i.nombre for i in obj.items.all()][:3]

    def get_actividad_principal(self, obj) -> dict | None:
        reco = _recomendacion(obj)
        primera = next(iter(reco.items.all()), None) if reco else None
        return {"nombre": primera.actividad.nombre, "duracion_min": primera.duracion_min} if primera else None


class CorreccionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Correccion
        fields = ["id", "item_id", "tipo", "valor_anterior", "valor_nuevo", "created_at"]


# --- Entrada -----------------------------------------------------------------


class EstimacionEntradaSerializer(serializers.Serializer):
    foto = serializers.FileField()
    consumida_at = serializers.DateTimeField(required=False, validators=[validar_no_futura])


class ItemEntradaSerializer(serializers.Serializer):
    alimento_id = serializers.IntegerField(required=False, min_value=1)
    nombre = serializers.CharField(required=False, min_length=1, max_length=100)
    kcal_100g = serializers.DecimalField(
        required=False, max_digits=6, decimal_places=2, min_value=Decimal("0"), max_value=Decimal("900")
    )
    porcion_g = serializers.DecimalField(
        max_digits=6, decimal_places=1, min_value=Decimal("1"), max_value=Decimal("2000")
    )

    def validate(self, datos):
        de_catalogo = "alimento_id" in datos
        libre = "nombre" in datos or "kcal_100g" in datos
        if de_catalogo == libre or (libre and not ("nombre" in datos and "kcal_100g" in datos)):
            raise serializers.ValidationError(
                "Indica un alimento del catálogo o un nombre con sus kcal por 100 g.", code="item_formato"
            )
        return datos


class ItemEdicionSerializer(ItemEntradaSerializer):
    porcion_g = serializers.DecimalField(
        required=False, max_digits=6, decimal_places=1, min_value=Decimal("1"), max_value=Decimal("2000")
    )

    def validate(self, datos):
        if not datos:
            raise serializers.ValidationError("Envía al menos un campo para corregir.", code="empty")
        if "alimento_id" in datos and "nombre" in datos:
            raise serializers.ValidationError("Usa alimentoId o nombre, no ambos.", code="item_formato")
        if "nombre" in datos and "kcal_100g" not in datos:
            raise serializers.ValidationError({"kcal_100g": "Es obligatorio cuando indicas un nombre."})
        if "kcal_100g" in datos and "nombre" not in datos:
            raise serializers.ValidationError({"nombre": "Es obligatorio cuando indicas kcal por 100 g."})
        return datos


class ComidaManualSerializer(serializers.Serializer):
    consumida_at = serializers.DateTimeField(required=False, validators=[validar_no_futura])
    items = ItemEntradaSerializer(many=True, allow_empty=False)

    def validate_items(self, items):
        if len(items) > settings.PANDA["ESTIMACION"]["MAX_ITEMS"]:
            raise serializers.ValidationError("Una comida puede tener hasta 20 alimentos.", code="max_items")
        return items


class ComidaPatchSerializer(serializers.Serializer):
    estado = serializers.ChoiceField(choices=[EstadoComida.CONFIRMADA], required=False)
    consumida_at = serializers.DateTimeField(required=False, validators=[validar_no_futura])

    def validate(self, datos):
        if not datos:
            raise serializers.ValidationError("Envía estado o consumidaAt.", code="empty")
        return datos


class HistorialFiltroSerializer(serializers.Serializer):
    limit = serializers.IntegerField(required=False, min_value=1, max_value=50)
    desde = serializers.DateField(required=False)
    hasta = serializers.DateField(required=False)
    estado = serializers.ChoiceField(choices=EstadoComida.choices, default=EstadoComida.CONFIRMADA)
