# panda/estimacion/resiliencia.py
import random
import threading
import time
from collections import deque

from django.conf import settings

from .puertos import ErrorVisionPermanente, ErrorVisionTransitorio, ResultadoVision, VisionProvider


class CircuitBreaker:
    """Tras N fallos consecutivos en la ventana, rechaza llamadas durante la pausa.
    El estado es por proceso de Gunicorn (suficiente para el MVP)."""

    def __init__(self, umbral: int, ventana_s: float, pausa_s: float, reloj=time.monotonic):
        self.umbral, self.ventana_s, self.pausa_s, self.reloj = umbral, ventana_s, pausa_s, reloj
        self._fallos: deque[float] = deque()
        self._abierto_hasta = 0.0
        self._lock = threading.Lock()  # workers gthread: varios hilos por proceso

    @property
    def abierto(self) -> bool:
        return self.reloj() < self._abierto_hasta

    def permitir(self) -> bool:
        with self._lock:
            return not self.abierto

    def registrar_exito(self) -> None:
        with self._lock:
            self._fallos.clear()

    def registrar_fallo(self) -> None:
        with self._lock:
            ahora = self.reloj()
            self._fallos.append(ahora)
            while self._fallos and ahora - self._fallos[0] > self.ventana_s:
                self._fallos.popleft()
            if len(self._fallos) >= self.umbral:
                self._abierto_hasta = ahora + self.pausa_s
                self._fallos.clear()


class ProveedorResiliente:
    """Envuelve a cualquier VisionProvider con presupuesto de tiempo, reintento y breaker."""

    def __init__(
        self,
        interno: VisionProvider,
        breaker: CircuitBreaker,
        reintentos: int = 1,
        min_restante_s: float = 3.0,
        reloj=time.monotonic,
        dormir=time.sleep,
    ):
        self.interno, self.breaker = interno, breaker
        self.reintentos, self.min_restante_s = reintentos, min_restante_s
        self.reloj, self.dormir = reloj, dormir
        self.nombre = interno.nombre

    def identificar(self, imagen_webp: bytes, timeout_s: float) -> ResultadoVision:
        if not self.breaker.permitir():
            raise ErrorVisionTransitorio("Circuito abierto")
        limite = self.reloj() + timeout_s
        intento = 0
        while True:
            try:
                resultado = self.interno.identificar(imagen_webp, timeout_s=limite - self.reloj())
            except ErrorVisionTransitorio:
                self.breaker.registrar_fallo()
                intento += 1
                espera = random.uniform(0.25, 0.5) * 2 ** (intento - 1)  # noqa: S311  jitter, no criptografía
                if intento > self.reintentos or (limite - self.reloj() - espera) < self.min_restante_s:
                    raise
                self.dormir(espera)
            except ErrorVisionPermanente:
                self.breaker.registrar_fallo()
                raise
            else:
                self.breaker.registrar_exito()
                return resultado


_breaker: CircuitBreaker | None = None
_lock_breaker = threading.Lock()


def breaker() -> CircuitBreaker:
    global _breaker
    with _lock_breaker:
        if _breaker is None:
            cfg = settings.PANDA["VISION"]
            _breaker = CircuitBreaker(cfg["CB_FALLOS"], cfg["CB_VENTANA_S"], cfg["CB_PAUSA_S"])
        return _breaker


def reiniciar_breaker() -> None:
    """Solo para pruebas."""
    global _breaker
    _breaker = None


def estado_vision() -> str:
    return "degraded" if _breaker is not None and _breaker.abierto else "ok"
