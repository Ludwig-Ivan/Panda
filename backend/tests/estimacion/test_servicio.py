import pytest

from panda.comun.errores import SinComidaDetectada, VisionNoDisponible
from panda.estimacion.adaptadores.fake import FakeVisionProvider
from panda.estimacion.puertos import AlimentoDetectado, ErrorVisionTransitorio, ResultadoVision
from panda.estimacion.services import EstimationService

pytestmark = pytest.mark.django_db


def _servicio(*alimentos, es_comida=True):
    return EstimationService(FakeVisionProvider(ResultadoVision(es_comida, list(alimentos), "fake", "1")))


def test_calcula_con_el_catalogo(catalogo):
    e = EstimationService(FakeVisionProvider()).estimar(b"img")
    assert (e.total.total, e.total.min, e.total.max) == (450, 350, 560)
    assert {i.fuente.value for i in e.items} == {"catalogo"}


def test_usa_la_kcal_de_la_ia_solo_si_no_hay_coincidencia(catalogo):
    e = _servicio(AlimentoDetectado("Sushi de salmón", 200, 0.9, kcal_100g_estimada=150)).estimar(b"img")
    assert e.items[0].fuente.value == "estimado_ia" and e.items[0].resultado.requiere_revision


def test_descarta_confianza_baja_y_salidas_absurdas(catalogo):
    servicio = _servicio(AlimentoDetectado("Tacos de pollo", 180, 0.2), AlimentoDetectado("Frijoles", 5000, 0.9))
    with pytest.raises(SinComidaDetectada):
        servicio.estimar(b"img")


def test_conserva_la_respuesta_original(catalogo):
    e = EstimationService(FakeVisionProvider()).estimar(b"img")
    assert e.original["kcal"]["total"] == 450 and len(e.original["detectados"]) == 2


def test_proveedor_caido_responde_503():
    class Caido:
        nombre = "caido"

        def identificar(self, imagen_webp, timeout_s):
            raise ErrorVisionTransitorio()

    with pytest.raises(VisionNoDisponible):
        EstimationService(Caido()).estimar(b"img")
