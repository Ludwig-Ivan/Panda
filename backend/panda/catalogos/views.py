from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework.response import Response
from rest_framework.views import APIView

from panda.comun.errores import SolicitudInvalida, aplanar_errores

from . import services
from .models import Actividad
from .serializers import ActividadSerializer, AlimentoSerializer, BusquedaAlimentosSerializer


class AlimentosView(APIView):
    @extend_schema(
        parameters=[OpenApiParameter("q", str, required=True), OpenApiParameter("limit", int)],
        responses=inline_serializer("ListaAlimentos", {"data": AlimentoSerializer(many=True)}),
        tags=["Catálogos"],
    )
    def get(self, request):
        filtros = BusquedaAlimentosSerializer(data=request.query_params)
        if not filtros.is_valid():
            raise SolicitudInvalida(details=aplanar_errores(filtros.errors))
        resultados = services.buscar_alimentos(filtros.validated_data["q"], filtros.validated_data["limit"])
        return Response({"data": AlimentoSerializer(resultados, many=True).data})


class ActividadesView(APIView):
    @extend_schema(
        responses=inline_serializer("ListaActividades", {"data": ActividadSerializer(many=True)}), tags=["Catálogos"]
    )
    def get(self, request):
        return Response({"data": ActividadSerializer(Actividad.objects.filter(activo=True), many=True).data})
