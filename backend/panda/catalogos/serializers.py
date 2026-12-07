from rest_framework import serializers

from .models import Actividad, Alimento


class AlimentoSerializer(serializers.ModelSerializer):
    kcal_100g = serializers.FloatField()
    porcion_tipica_g = serializers.FloatField(allow_null=True)

    class Meta:
        model = Alimento
        fields = ["id", "nombre", "kcal_100g", "porcion_tipica_g"]


class ActividadSerializer(serializers.ModelSerializer):
    met = serializers.FloatField()

    class Meta:
        model = Actividad
        fields = ["id", "nombre", "met", "intensidad"]


class BusquedaAlimentosSerializer(serializers.Serializer):
    q = serializers.CharField(min_length=2, max_length=50)
    limit = serializers.IntegerField(min_value=1, max_value=20, default=10)
