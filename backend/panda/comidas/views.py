# panda/comidas/views.py
from djangorestframework_camel_case.parser import CamelCaseMultiPartParser
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle, UserRateThrottle
from rest_framework.views import APIView

from panda.comun.idempotencia import con_idempotencia
from panda.identidad.permisos import TienePerfilYConsentimientos

from . import services
from .serializers import (
    ComidaManualSerializer,
    ComidaSerializer,
    EstimacionEntradaSerializer,
)

PERMISOS_CON_PERFIL = [IsAuthenticated, TienePerfilYConsentimientos]


def respuesta_comida(comida, codigo=status.HTTP_200_OK):
    headers = {"Location": f"/api/v1/comidas/{comida.id}"} if codigo == status.HTTP_201_CREATED else None
    return Response(ComidaSerializer(comida).data, status=codigo, headers=headers)


class EstimacionesView(APIView):
    parser_classes = [CamelCaseMultiPartParser]
    permission_classes = PERMISOS_CON_PERFIL
    throttle_classes = [UserRateThrottle, ScopedRateThrottle]
    throttle_scope = "estimaciones"

    @extend_schema(
        request={"multipart/form-data": EstimacionEntradaSerializer},
        responses={201: ComidaSerializer},
        parameters=[OpenApiParameter("Idempotency-Key", str, OpenApiParameter.HEADER)],
        tags=["Estimaciones"],
    )
    def post(self, request):
        entrada = EstimacionEntradaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)

        def ejecutar():
            comida = services.crear_comida_desde_foto(
                request.user, entrada.validated_data["foto"], entrada.validated_data.get("consumida_at")
            )
            return respuesta_comida(comida, status.HTTP_201_CREATED)

        return con_idempotencia(request, ejecutar)


class ComidasView(APIView):
    def get_permissions(self):
        clases = PERMISOS_CON_PERFIL if self.request.method == "POST" else [IsAuthenticated]
        return [c() for c in clases]

    @extend_schema(request=ComidaManualSerializer, responses={201: ComidaSerializer}, tags=["Comidas"])
    def post(self, request):
        entrada = ComidaManualSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)

        def ejecutar():
            comida = services.crear_comida_manual(
                request.user, entrada.validated_data["items"], entrada.validated_data.get("consumida_at")
            )
            return respuesta_comida(comida, status.HTTP_201_CREATED)

        return con_idempotencia(request, ejecutar)


class ComidaDetalleView(APIView):
    @extend_schema(responses=ComidaSerializer, tags=["Comidas"])
    def get(self, request, comida_id):
        return respuesta_comida(services.obtener_comida(request.user, comida_id))
