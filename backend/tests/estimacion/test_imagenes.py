from io import BytesIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from panda.comun.errores import ArchivoMuyGrande, FormatoNoSoportado, ImagenMuyPequena
from panda.estimacion.imagenes import procesar_foto


def _jpeg(ancho=2000, alto=1500, con_exif=True):
    buffer = BytesIO()
    imagen = Image.new("RGB", (ancho, alto), "orange")
    if con_exif:
        exif = Image.Exif()
        exif[0x010F] = "MarcaDePrueba"  # Make
        exif[0x0112] = 6  # Orientation: girada 90°
        imagen.save(buffer, "JPEG", exif=exif)
    else:
        imagen.save(buffer, "JPEG")
    return SimpleUploadedFile("foto.jpg", buffer.getvalue(), content_type="image/jpeg")


def test_quita_exif_respeta_la_orientacion_y_reduce():
    salida = Image.open(BytesIO(procesar_foto(_jpeg())))
    assert salida.format == "WEBP"
    assert salida.size == (960, 1280)  # rotada según el EXIF y limitada a 1280 px
    assert len(salida.getexif()) == 0  # RNF-SG-09: sin metadatos


def test_rechaza_imagen_pequena():
    with pytest.raises(ImagenMuyPequena):
        procesar_foto(_jpeg(300, 200, con_exif=False))


def test_rechaza_texto_disfrazado_de_jpg():
    with pytest.raises(FormatoNoSoportado):
        procesar_foto(SimpleUploadedFile("x.jpg", b"no soy una imagen", content_type="image/jpeg"))


def test_rechaza_archivos_de_mas_de_10_mb(settings):
    settings.PANDA = {**settings.PANDA, "ESTIMACION": {**settings.PANDA["ESTIMACION"], "MAX_FOTO_BYTES": 10}}
    with pytest.raises(ArchivoMuyGrande):
        procesar_foto(_jpeg(con_exif=False))


def test_panoramica_no_queda_por_debajo_de_la_resolucion_minima():
    # 4000×1000 pasa la validación; reducida a 1280 px quedaría en 1280×320 y el servicio de IA la rechazaría.
    salida = Image.open(BytesIO(procesar_foto(_jpeg(4000, 1000, con_exif=False))))
    assert min(salida.size) >= 480 and salida.size == (1920, 480)
