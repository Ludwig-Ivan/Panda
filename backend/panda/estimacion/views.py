"""Endpoints que usan el servicio de IA: comida por texto, actividad y asistente (HU-86 · SCRUM-739, HU-63)."""

from datetime import timedelta

from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from panda.comidas.models import Comida
from panda.comun.errores import PerfilIncompleto
from panda.identidad.models import Perfil
from panda.identidad.permisos import TienePerfilYConsentimientos

from .ia_cliente import ClienteIA
from .serializers import (
    CalculoActividadEntradaSerializer,
    ComidaSerializer,
    ComidaTextoSerializer,
    PreguntaSerializer,
    RespuestaAsistenteSerializer,
    TextoEntradaSerializer,
)
from .texto import crear_comida_desde_texto

ERRORES_IA = {
    502: {"description": "AI_BAD_RESPONSE: el servicio de IA respondió algo inesperado"},
    503: {"description": "AI_UNAVAILABLE: el servicio de IA no respondió tras un reintento"},
}


def _perfil(usuario) -> Perfil:
    perfil = Perfil.objects.filter(usuario=usuario).first()
    if perfil is None:
        raise PerfilIncompleto()
    return perfil


class ComidaTextoView(APIView):
    """Registra una comida a partir de una descripción. Queda en borrador para que la persona la confirme."""

    permission_classes = [IsAuthenticated, TienePerfilYConsentimientos]  # RD-01, igual que la foto
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "estimaciones"

    @extend_schema(
        request=TextoEntradaSerializer,
        responses={201: ComidaTextoSerializer, 422: {"description": "TEXT_NOT_UNDERSTOOD o FOOD_NOT_FOUND"}}
        | ERRORES_IA,
        tags=["Comidas"],
    )
    def post(self, request):
        entrada = TextoEntradaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        resultado = ClienteIA().estimar_texto(entrada.validated_data["texto"])
        comida = crear_comida_desde_texto(request.user, resultado, entrada.validated_data.get("consumida_at"))
        cuerpo = {
            # La comida ya creada (para confirmarla) y la lectura del agente de IA:
            # qué entendió, cuánto estimó por alimento y de qué fuente salió cada valor.
            "comida": ComidaSerializer(comida).data,
            "alimentos": resultado["alimentos"],
            "totales": resultado["totales"],
            "fuentes": [
                {k: a[k] for k in ("ingrediente", "coincidencia", "fuente", "porcion")} for a in resultado["alimentos"]
            ],
            "no_encontrados": resultado["no_encontrados"],
            "avisos": resultado["avisos"],
        }
        return Response(cuerpo, status=status.HTTP_201_CREATED)


class ActividadCatalogoView(APIView):
    """Actividades del compendio 2024 que corresponde a la edad del perfil."""

    @extend_schema(
        parameters=[OpenApiParameter("categoria", str)], responses={200: dict} | ERRORES_IA, tags=["Actividad"]
    )
    def get(self, request):
        perfil = _perfil(request.user)
        categoria = (request.query_params.get("categoria") or "").strip()[:40] or None
        return Response(ClienteIA().catalogo_actividad(perfil.edad, categoria))


class ActividadCalculoView(APIView):
    """Minutos de una actividad para el gasto de unas kcal, con el peso y la edad del perfil (HU-85)."""

    @extend_schema(request=CalculoActividadEntradaSerializer, responses={200: dict} | ERRORES_IA, tags=["Actividad"])
    def post(self, request):
        entrada = CalculoActividadEntradaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        perfil = _perfil(request.user)
        datos = {**entrada.validated_data, "peso_kg": float(perfil.peso_kg), "edad": perfil.edad}
        return Response(ClienteIA().calcular_actividad(**datos))


def contexto_del_usuario(usuario) -> dict:
    """Solo datos de quien pregunta: su perfil y sus comidas de las últimas 24 horas (sin fotos ni ids)."""
    perfil = Perfil.objects.filter(usuario=usuario).first()
    desde = timezone.now() - timedelta(hours=24)
    comidas = Comida.objects.filter(usuario=usuario, consumida_at__gte=desde).prefetch_related("items")
    return {
        "perfil": None
        if perfil is None
        else {
            "edad": perfil.edad,
            "sexo": perfil.sexo,
            "peso_kg": float(perfil.peso_kg),
            "estatura_cm": float(perfil.estatura_cm),
            "nivel_actividad": perfil.nivel_actividad,
        },
        "comidas_hoy": [
            {"descripcion": (", ".join(i.nombre for i in c.items.all()) or "Comida")[:200], "kcal": c.kcal_total}
            for c in comidas.order_by("consumida_at")[:20]
        ],
    }


class AsistenteView(APIView):
    """Asistente de alimentación (HU-63). Las conversaciones no se guardan."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "asistente"

    @extend_schema(
        request=PreguntaSerializer, responses={200: RespuestaAsistenteSerializer} | ERRORES_IA, tags=["Asistente"]
    )
    def post(self, request):
        entrada = PreguntaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        datos = {
            "mensaje": entrada.validated_data["mensaje"],
            "historial": entrada.validated_data.get("historial", []),
            "contexto": contexto_del_usuario(request.user),
        }
        r = ClienteIA().responder_asistente(datos)
        return Response({"respuesta": r["respuesta"], "en_tema": r["en_tema"]})
