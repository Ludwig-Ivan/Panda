"""Estado del servicio de IA para GET /health del backend (T-265).

Consulta GET {IA_SERVICE_URL}/ready con un timeout corto y guarda el resultado 15 s en la caché, para que /health
no dependa de la latencia del servicio de IA ni lo sature. El backend sigue sano aunque la IA no lo esté: existe el
registro manual (RNF-CF-02), así que este valor informa, no tumba /health.
"""

import httpx
from django.conf import settings
from django.core.cache import cache

CLAVE_CACHE = "salud:servicio_ia"
TTL_S = 15
TIMEOUT_S = 1.0


def estado_servicio_ia() -> str:
    """ok · cargando (503 MODEL_NOT_READY) · caido (sin respuesta u otro código) · sin_configurar."""
    url = (settings.PANDA["VISION"]["IA_SERVICE_URL"] or "").rstrip("/")
    if not url:
        return "sin_configurar"
    estado = cache.get(CLAVE_CACHE)
    if estado is None:
        try:
            r = httpx.get(f"{url}/ready", timeout=TIMEOUT_S)
            estado = "ok" if r.status_code == 200 else "cargando" if r.status_code == 503 else "caido"
        except httpx.HTTPError:
            estado = "caido"
        cache.set(CLAVE_CACHE, estado, TTL_S)
    return estado
