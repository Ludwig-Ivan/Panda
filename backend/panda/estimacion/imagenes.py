"""RF-02, RNF-SG-05, RNF-SG-09: valida por contenido, quita EXIF y re-codifica a WebP."""

import io

from django.conf import settings
from PIL import Image, ImageOps, UnidentifiedImageError

from panda.comun.errores import ArchivoMuyGrande, FormatoNoSoportado, ImagenMuyPequena

Image.MAX_IMAGE_PIXELS = 40_000_000  # protege contra bombas de descompresión
FORMATOS_ADMITIDOS = {"JPEG", "PNG", "WEBP"}


def procesar_foto(archivo) -> bytes:
    cfg = settings.PANDA["ESTIMACION"]
    if archivo.size > cfg["MAX_FOTO_BYTES"]:
        raise ArchivoMuyGrande()
    try:
        with Image.open(archivo) as original:
            if original.format not in FORMATOS_ADMITIDOS:  # magic bytes, no la extensión
                raise FormatoNoSoportado()
            original.load()
            imagen = ImageOps.exif_transpose(original)  # respeta la orientación antes de tirar el EXIF
            ancho, alto = imagen.size
            if max(ancho, alto) < cfg["MIN_LADO_MAYOR"] or min(ancho, alto) < cfg["MIN_LADO_MENOR"]:
                raise ImagenMuyPequena()
            imagen = imagen.convert("RGB")
            imagen.thumbnail((cfg["LADO_MAXIMO"], cfg["LADO_MAXIMO"]))
            salida = io.BytesIO()
            imagen.save(salida, format="WEBP", quality=80, method=4)  # sin exif=: se descartan metadatos
            return salida.getvalue()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as exc:
        raise FormatoNoSoportado() from exc
