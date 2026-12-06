from django.http import HttpResponseRedirect
from djangorestframework_camel_case.parser import CamelCaseMultiPartParser
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle, UserRateThrottle
from rest_framework.views import APIView

from panda.comun.errores import ConfirmacionRequerida, SolicitudInvalida, aplanar_errores
from panda.comun.idempotencia import con_idempotencia
from panda.comun.paginacion import PaginacionCursor
from panda.identidad.permisos import TienePerfilYConsentimientos

from . import services
from .models import Correccion
from .serializers import (
    ComidaManualSerializer,
    ComidaPatchSerializer,
    ComidaResumenSerializer,
    ComidaSerializer,
    CorreccionSerializer,
    EstimacionEntradaSerializer,
    HistorialFiltroSerializer,
    ItemEdicionSerializer,
    ItemEntradaSerializer,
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

    @extend_schema(
        parameters=[HistorialFiltroSerializer, OpenApiParameter("cursor", str)],
        responses=ComidaResumenSerializer(many=True),
        tags=["Comidas"],
    )
    def get(self, request):
        filtros = HistorialFiltroSerializer(data=request.query_params)
        if not filtros.is_valid():
            raise SolicitudInvalida(details=aplanar_errores(filtros.errors))
        paginador = PaginacionCursor()
        pagina = paginador.paginate_queryset(
            services.historial(request.user, **filtros.validated_data), request, view=self
        )
        return paginador.get_paginated_response(ComidaResumenSerializer(pagina, many=True).data)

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

    @extend_schema(
        operation_id="comidas_historial_destroy",  # evita colisión con DELETE /comidas/{id}
        parameters=[OpenApiParameter("X-Confirm", str, OpenApiParameter.HEADER, required=True)],
        responses={204: None},
        tags=["Comidas"],
    )
    def delete(self, request):
        if request.headers.get("X-Confirm") != "eliminar-historial":
            raise ConfirmacionRequerida()
        services.eliminar_historial(request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ComidaDetalleView(APIView):
    @extend_schema(responses=ComidaSerializer, tags=["Comidas"])
    def get(self, request, comida_id):
        return respuesta_comida(services.obtener_comida(request.user, comida_id))

    @extend_schema(request=ComidaPatchSerializer, responses=ComidaSerializer, tags=["Comidas"])
    def patch(self, request, comida_id):
        entrada = ComidaPatchSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        return respuesta_comida(services.actualizar_comida(request.user, comida_id, **entrada.validated_data))

    @extend_schema(responses={204: None}, tags=["Comidas"])
    def delete(self, request, comida_id):
        services.eliminar_comida(request.user, comida_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ComidaFotoView(APIView):
    @extend_schema(parameters=[OpenApiParameter("redirect", bool)], responses={302: None}, tags=["Comidas"])
    def get(self, request, comida_id):
        url = services.url_foto(request.user, comida_id)
        if request.query_params.get("redirect") == "false":
            return Response({"url": url, "expira_en": 600})
        return HttpResponseRedirect(url)

    @extend_schema(responses={204: None}, tags=["Comidas"])
    def delete(self, request, comida_id):
        services.eliminar_foto(request.user, comida_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ItemsView(APIView):
    permission_classes = PERMISOS_CON_PERFIL

    @extend_schema(request=ItemEntradaSerializer, responses=ComidaSerializer, tags=["Correcciones"])
    def post(self, request, comida_id):
        entrada = ItemEntradaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        return respuesta_comida(services.agregar_item(request.user, comida_id, entrada.validated_data))


class ItemDetalleView(APIView):
    permission_classes = PERMISOS_CON_PERFIL

    @extend_schema(request=ItemEdicionSerializer, responses=ComidaSerializer, tags=["Correcciones"])
    def patch(self, request, comida_id, item_id):
        entrada = ItemEdicionSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        return respuesta_comida(services.editar_item(request.user, comida_id, item_id, entrada.validated_data))

    @extend_schema(responses=ComidaSerializer, tags=["Correcciones"])
    def delete(self, request, comida_id, item_id):
        return respuesta_comida(services.eliminar_item(request.user, comida_id, item_id))


class CorreccionesView(APIView):
    @extend_schema(responses=CorreccionSerializer(many=True), tags=["Correcciones"])
    def get(self, request, comida_id):
        services.obtener_comida(request.user, comida_id)  # 404 si no es suya
        correcciones = Correccion.objects.filter(comida_id=comida_id)
        return Response({"data": CorreccionSerializer(correcciones, many=True).data})
