import pytest

from panda.estimacion.adaptadores.fake import RESPUESTA_POR_DEFECTO, FakeVisionProvider
from panda.estimacion.puertos import ErrorVisionPermanente, ErrorVisionTransitorio, ResultadoVision
from panda.estimacion.resiliencia import CircuitBreaker, ProveedorResiliente

OK = ResultadoVision(True, [], "prueba", "1")


class Reloj:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class Secuencia:
    """Proveedor de prueba que devuelve (o lanza) las respuestas en orden."""

    nombre = "prueba"

    def __init__(self, *respuestas):
        self.respuestas, self.llamadas = list(respuestas), 0

    def identificar(self, imagen_webp, timeout_s):
        self.llamadas += 1
        respuesta = self.respuestas.pop(0)
        if isinstance(respuesta, Exception):
            raise respuesta
        return respuesta


def _resiliente(interno, reloj=None):
    reloj = reloj or Reloj()
    return ProveedorResiliente(
        interno,
        CircuitBreaker(5, 60, 30, reloj=reloj),
        reintentos=1,
        min_restante_s=3.0,
        reloj=reloj,
        dormir=lambda _s: None,
    )


def test_fake_devuelve_la_respuesta_configurada():
    assert FakeVisionProvider().identificar(b"", 1) is RESPUESTA_POR_DEFECTO


def test_reintenta_una_vez_un_error_transitorio():
    interno = Secuencia(ErrorVisionTransitorio(), OK)
    assert _resiliente(interno).identificar(b"x", timeout_s=13) is OK
    assert interno.llamadas == 2


def test_no_reintenta_si_no_queda_presupuesto():
    reloj = Reloj()

    class Lento(Secuencia):
        def identificar(self, imagen_webp, timeout_s):
            reloj.t += 12  # el proveedor tardó 12 s
            return super().identificar(imagen_webp, timeout_s)

    interno = Lento(ErrorVisionTransitorio(), OK)
    with pytest.raises(ErrorVisionTransitorio):
        _resiliente(interno, reloj).identificar(b"x", timeout_s=13)
    assert interno.llamadas == 1


def test_error_permanente_no_se_reintenta():
    interno = Secuencia(ErrorVisionPermanente())
    with pytest.raises(ErrorVisionPermanente):
        _resiliente(interno).identificar(b"x", timeout_s=13)
    assert interno.llamadas == 1


def test_el_breaker_se_abre_tras_cinco_fallos_y_se_cierra_tras_la_pausa():
    reloj = Reloj()
    breaker = CircuitBreaker(5, 60, 30, reloj=reloj)
    for _ in range(5):
        breaker.registrar_fallo()
    assert not breaker.permitir()
    reloj.t += 31
    assert breaker.permitir()
