from panda.estimacion.puertos import AlimentoDetectado, ResultadoVision

RESPUESTA_POR_DEFECTO = ResultadoVision(
    es_comida=True,
    alimentos=[
        AlimentoDetectado("Tacos de pollo", 180, 0.84),
        AlimentoDetectado("Frijoles de la olla", 150, 0.46),
    ],
    proveedor="fake",
    modelo_version="fake-1",
)


class FakeVisionProvider:
    """Respuestas fijas, sin red ni costo. Se usa en desarrollo y en pruebas."""

    nombre = "fake"

    def __init__(self, respuesta: ResultadoVision | None = None):
        self.respuesta = respuesta or RESPUESTA_POR_DEFECTO

    def identificar(self, imagen_webp: bytes, timeout_s: float) -> ResultadoVision:
        return self.respuesta
