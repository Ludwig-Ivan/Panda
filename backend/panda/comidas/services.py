from datetime import timedelta
from decimal import Decimal

import structlog
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import Prefetch
from django.utils import timezone

from panda.catalogos.models import Alimento
from panda.comun.almacenamiento import borrar_fotos_al_confirmar
from panda.comun.errores import ErrorValidacion, LimiteDiarioAlcanzado, NoEncontrado, UltimoItem
from panda.dominio import calorias as dc
from panda.estimacion.imagenes import procesar_foto
from panda.estimacion.services import EstimationService
from panda.recomendacion.models import RecomendacionItem
from panda.recomendacion.services import regenerar_recomendacion

from .models import Comida, ComidaItem, Correccion, EstadoComida, FuenteKcal, OrigenComida, OrigenItem, TipoCorreccion

log = structlog.get_logger(__name__)
KCAL_MAXIMAS = 5000


# --- Consultas -----------------------------------------------------------


def consulta_detalle():
    """Detalle con ≤ 4 consultas: comida+recomendación, items, items de recomendación con actividad."""
    return Comida.objects.select_related("recomendacion").prefetch_related(
        "items",
        Prefetch("recomendacion__items", queryset=RecomendacionItem.objects.select_related("actividad")),
    )


def obtener_comida(usuario, comida_id) -> Comida:
    comida = consulta_detalle().filter(pk=comida_id, usuario=usuario).first()
    if comida is None:
        raise NoEncontrado()  # también si es de otro usuario: no se revela que existe
    return comida


def _bloquear(usuario, comida_id) -> Comida:
    """select_for_update evita carreras entre dos correcciones simultáneas."""
    comida = Comida.objects.select_for_update().filter(pk=comida_id, usuario=usuario).first()
    if comida is None:
        raise NoEncontrado()
    return comida


def historial(usuario, estado=EstadoComida.CONFIRMADA, desde=None, hasta=None, **_):
    qs = consulta_detalle().filter(usuario=usuario, estado=estado)
    if desde:
        qs = qs.filter(consumida_at__date__gte=desde)
    if hasta:
        qs = qs.filter(consumida_at__date__lte=hasta)
    return qs


# --- Utilidades internas ---------------------------------------------------


def _instantanea(item: ComidaItem) -> dict:
    return {
        "alimento_id": item.alimento_id,
        "nombre": item.nombre,
        "porcion_g": float(item.porcion_g),
        "kcal_100g": float(item.kcal_100g),
        "kcal": item.kcal,
        "confianza": float(item.confianza) if item.confianza is not None else None,
        "origen": item.origen,
        "fuente_kcal": item.fuente_kcal,
    }


def _datos_item_usuario(entrada: dict) -> dict:
    """Item capturado o corregido por el usuario (catálogo o nombre libre)."""
    if entrada.get("alimento_id") is not None:
        alimento = Alimento.objects.filter(pk=entrada["alimento_id"], activo=True).first()
        if alimento is None:
            raise NoEncontrado("No encontramos ese alimento en el catálogo.")
        nombre, kcal_100g, fuente = alimento.nombre, alimento.kcal_100g, FuenteKcal.CATALOGO
    else:
        alimento, nombre, kcal_100g, fuente = None, entrada["nombre"].strip(), entrada["kcal_100g"], FuenteKcal.USUARIO
    porcion = Decimal(entrada["porcion_g"])
    r = dc.calcular_item(dc.EntradaItem(float(porcion), float(kcal_100g), None, dc.FuenteKcal(fuente), True))
    return {
        "alimento": alimento,
        "nombre": nombre,
        "porcion_g": porcion,
        "kcal_100g": kcal_100g,
        "kcal": r.kcal,
        "kcal_min": r.kcal_min,
        "kcal_max": r.kcal_max,
        "confianza": None,
        "origen": OrigenItem.USUARIO,
        "fuente_kcal": fuente,
    }


def _recalcular(comida: Comida, perfil) -> None:
    """RF-07b: total, rango y recomendación sin volver a llamar a visión."""
    items = list(comida.items.all())
    total = dc.totalizar(dc.ResultadoItem(i.kcal, i.kcal_min, i.kcal_max) for i in items)
    if total.total > KCAL_MAXIMAS:
        raise ErrorValidacion(
            "La comida supera el máximo de 5000 kcal. Revisa las porciones.",
            details=[{"field": "porcionG", "issue": "max_total_kcal"}],
        )
    comida.kcal_total, comida.kcal_min, comida.kcal_max = total.total, total.min, total.max
    comida.save(update_fields=["kcal_total", "kcal_min", "kcal_max", "updated_at"])
    regenerar_recomendacion(comida, perfil)


def _guardar_foto(comida: Comida, imagen: bytes) -> None:
    """Si R2 falla, la estimación continúa sin foto (Architecture §10)."""
    try:
        comida.foto.save(f"{comida.id}.webp", ContentFile(imagen), save=False)
    except Exception:  # noqa: BLE001
        log.warning("foto_no_guardada", exc_info=True)
        comida.foto = None


def verificar_limite_diario(usuario) -> None:
    desde = timezone.now() - timedelta(hours=24)
    usadas = Comida.objects.filter(usuario=usuario, origen=OrigenComida.FOTO, created_at__gte=desde).count()
    if usadas >= settings.PANDA["ESTIMACION"]["LIMITE_DIARIO"]:
        raise LimiteDiarioAlcanzado(retry_after=3600)


# --- Casos de uso ----------------------------------------------------------


def crear_comida_desde_foto(usuario, archivo, consumida_at=None) -> Comida:
    verificar_limite_diario(usuario)
    perfil = usuario.perfil
    imagen = procesar_foto(archivo)
    estimacion = EstimationService().estimar(imagen)  # fuera de la transacción: puede tardar segundos

    with transaction.atomic():
        comida = Comida(
            usuario=usuario,
            origen=OrigenComida.FOTO,
            consumida_at=consumida_at or timezone.now(),
            estimacion_original=estimacion.original,
            proveedor_vision=estimacion.proveedor[:50],
            modelo_version=estimacion.modelo_version[:80],
        )
        if usuario.guardar_fotos:
            _guardar_foto(comida, imagen)  # se sube antes del commit; si falla el commit, la limpia el job semanal
        comida.save()
        ComidaItem.objects.bulk_create(
            [
                ComidaItem(
                    comida=comida,
                    alimento=i.alimento,
                    nombre=i.nombre,
                    porcion_g=Decimal(str(i.gramos)),
                    kcal_100g=Decimal(str(i.kcal_100g)),
                    kcal=i.resultado.kcal,
                    kcal_min=i.resultado.kcal_min,
                    kcal_max=i.resultado.kcal_max,
                    confianza=Decimal(str(round(i.confianza, 2))),
                    origen=OrigenItem.IA,
                    fuente_kcal=i.fuente.value,
                )
                for i in estimacion.items
            ]
        )
        _recalcular(comida, perfil)
    return obtener_comida(usuario, comida.id)


def crear_comida_manual(usuario, items: list[dict], consumida_at=None) -> Comida:
    perfil = usuario.perfil
    with transaction.atomic():
        comida = Comida.objects.create(
            usuario=usuario,
            origen=OrigenComida.MANUAL,
            estado=EstadoComida.CONFIRMADA,
            consumida_at=consumida_at or timezone.now(),
        )
        ComidaItem.objects.bulk_create([ComidaItem(comida=comida, **_datos_item_usuario(e)) for e in items])
        _recalcular(comida, perfil)
    return obtener_comida(usuario, comida.id)


def agregar_item(usuario, comida_id, entrada: dict) -> Comida:
    with transaction.atomic():
        comida = _bloquear(usuario, comida_id)
        if comida.items.count() >= settings.PANDA["ESTIMACION"]["MAX_ITEMS"]:
            raise ErrorValidacion(
                "Una comida puede tener hasta 20 alimentos.", details=[{"field": "items", "issue": "max_items"}]
            )
        item = ComidaItem.objects.create(comida=comida, **_datos_item_usuario(entrada))
        Correccion.objects.create(
            comida=comida, item_id=item.id, tipo=TipoCorreccion.AGREGAR, valor_nuevo=_instantanea(item)
        )
        _recalcular(comida, usuario.perfil)
    return obtener_comida(usuario, comida_id)


def editar_item(usuario, comida_id, item_id, cambios: dict) -> Comida:
    with transaction.atomic():
        comida = _bloquear(usuario, comida_id)
        item = comida.items.filter(pk=item_id).first()
        if item is None:
            raise NoEncontrado()
        antes = _instantanea(item)
        if "alimento_id" in cambios or "nombre" in cambios:
            datos = _datos_item_usuario({**cambios, "porcion_g": cambios.get("porcion_g", item.porcion_g)})
        else:  # solo cambia la porción: se conserva el alimento y su fuente
            porcion = Decimal(cambios["porcion_g"])
            r = dc.calcular_item(
                dc.EntradaItem(float(porcion), float(item.kcal_100g), None, dc.FuenteKcal(item.fuente_kcal), True)
            )
            datos = {
                "porcion_g": porcion,
                "kcal": r.kcal,
                "kcal_min": r.kcal_min,
                "kcal_max": r.kcal_max,
                "confianza": None,
                "origen": OrigenItem.USUARIO,
            }
        for campo, valor in datos.items():
            setattr(item, campo, valor)
        item.save()
        Correccion.objects.create(
            comida=comida,
            item_id=item.id,
            tipo=TipoCorreccion.EDITAR,
            valor_anterior=antes,
            valor_nuevo=_instantanea(item),
        )
        _recalcular(comida, usuario.perfil)
    return obtener_comida(usuario, comida_id)


def eliminar_item(usuario, comida_id, item_id) -> Comida:
    with transaction.atomic():
        comida = _bloquear(usuario, comida_id)
        item = comida.items.filter(pk=item_id).first()
        if item is None:
            raise NoEncontrado()
        if comida.estado == EstadoComida.CONFIRMADA and comida.items.count() == 1:
            raise UltimoItem()  # RD-06
        Correccion.objects.create(
            comida=comida, item_id=item.id, tipo=TipoCorreccion.ELIMINAR, valor_anterior=_instantanea(item)
        )
        item.delete()
        _recalcular(comida, usuario.perfil)
    return obtener_comida(usuario, comida_id)


def actualizar_comida(usuario, comida_id, estado=None, consumida_at=None) -> Comida:
    with transaction.atomic():
        comida = _bloquear(usuario, comida_id)
        campos = ["updated_at"]
        confirmada = False
        if consumida_at is not None:
            comida.consumida_at = consumida_at
            campos.append("consumida_at")
        if estado == EstadoComida.CONFIRMADA and comida.estado != EstadoComida.CONFIRMADA:
            if not comida.items.exists():
                raise ErrorValidacion(
                    "Agrega al menos un alimento antes de guardar.", details=[{"field": "items", "issue": "empty"}]
                )
            comida.estado = EstadoComida.CONFIRMADA
            campos.append("estado")
            confirmada = True
        comida.save(update_fields=campos)
        # Al confirmar sin editar porciones no hubo PATCH de items, así que la
        # recomendación de actividad todavía no existe: se genera aquí.
        if confirmada:
            _recalcular(comida, usuario.perfil)
    return obtener_comida(usuario, comida_id)


def eliminar_comida(usuario, comida_id) -> None:
    with transaction.atomic():
        comida = _bloquear(usuario, comida_id)
        clave = comida.foto.name if comida.foto else None
        comida.delete()
        borrar_fotos_al_confirmar([clave])


def eliminar_historial(usuario) -> None:
    with transaction.atomic():
        qs = Comida.objects.filter(usuario=usuario)
        claves = list(qs.exclude(foto__isnull=True).exclude(foto="").values_list("foto", flat=True))
        qs.delete()
        borrar_fotos_al_confirmar(claves)


def eliminar_foto(usuario, comida_id) -> None:
    with transaction.atomic():
        comida = _bloquear(usuario, comida_id)
        if not comida.foto:
            raise NoEncontrado("Esta comida no tiene foto.")
        clave = comida.foto.name
        comida.foto = None
        comida.save(update_fields=["foto", "updated_at"])
        borrar_fotos_al_confirmar([clave])


def url_foto(usuario, comida_id) -> str:
    comida = Comida.objects.filter(pk=comida_id, usuario=usuario).only("foto").first()
    if comida is None or not comida.foto:
        raise NoEncontrado("Esta comida no tiene foto.")
    return default_storage.url(comida.foto.name)  # URL prefirmada de R2, 10 min
