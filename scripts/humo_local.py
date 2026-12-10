"""Prueba de humo del entorno local por HTTP real (T-268 · Guía de Integración, paso 5.4).

Recorre el flujo como lo haría el frontend contra el backend del compose:
health → IA lista → login demo → foto → panorámica → texto → catálogo → cálculo → asistente.

    docker compose up -d --build
    pip install httpx pillow          # una vez, en tu máquina
    python scripts/humo_local.py      # sale con 1 si falla un paso obligatorio

El texto es solo un AVISO (no hace fallar la prueba) porque depende de tener BAM.xlsx o IA_USDA_API_KEY.
Variables opcionales: PANDA_API_URL (por omisión http://localhost:8000) e IA_URL (http://localhost:8100).
"""

import io
import os
import sys
import uuid

import httpx
from PIL import Image

# Windows consola (cp1252) no imprime flechas/unicode por defecto.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

API = os.environ.get("PANDA_API_URL", "http://localhost:8000").rstrip("/")
IA = os.environ.get("IA_URL", "http://localhost:8100").rstrip("/")
DEMO = {"email": "demo@panda.local", "password": "Panda2026demo"}  # crear_usuario_demo (solo DEBUG)

fallos: list[str] = []


def paso(nombre: str, ok: bool, detalle: str = "", obligatorio: bool = True) -> None:
    etiqueta = "OK  " if ok else ("FALLA" if obligatorio else "AVISO")
    print(f"[{etiqueta}] {nombre} · {detalle}")
    if not ok and obligatorio:
        fallos.append(nombre)


def foto(ancho: int = 1280, alto: int = 960) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (ancho, alto), (190, 120, 60)).save(buffer, "JPEG")
    return buffer.getvalue()


def codigo_error(r: httpx.Response) -> str:
    try:
        return r.json().get("error", {}).get("code", "")
    except ValueError:
        return ""


def subir_foto(c: httpx.Client, contenido: bytes, nombre: str) -> httpx.Response:
    return c.post(
        "/api/v1/estimaciones",
        files={"foto": (nombre, contenido, "image/jpeg")},
        headers={"Idempotency-Key": str(uuid.uuid4())},
    )


def main() -> int:
    with httpx.Client(base_url=API, timeout=60) as c:
        try:
            r = c.get("/health")
        except httpx.HTTPError as exc:
            print(f"[FALLA] GET /health · {type(exc).__name__}: no hay backend en {API} (¿docker compose up -d?)")
            return 1
        paso(
            "GET /health",
            r.status_code == 200,
            f"checks={r.json().get('checks') if r.status_code == 200 else r.status_code}",
        )

        try:
            listo = httpx.get(f"{IA}/ready", timeout=5)
            paso("Servicio de IA listo", listo.status_code == 200, listo.json().get("status", str(listo.status_code)))
        except httpx.HTTPError as exc:
            paso("Servicio de IA listo", False, type(exc).__name__)

        login = c.post("/api/v1/auth/login", json=DEMO)
        paso("Login del usuario demo", login.status_code == 200, f"HTTP {login.status_code}")
        if login.status_code != 200:
            print("\nSin sesión no se puede seguir. ¿Corriste crear_usuario_demo con DEBUG=true?")
            return 1
        c.headers["Authorization"] = f"Bearer {login.json()['accessToken']}"

        r = subir_foto(c, foto(), "comida.jpg")
        detalle = f"HTTP {r.status_code}"
        if r.status_code == 201:
            detalle += f" · kcal={r.json().get('kcal')}"
        elif codigo_error(r):
            detalle += f" · {codigo_error(r)}"
        paso("Foto → comida en borrador (visión)", r.status_code in (201, 422), detalle)

        r = subir_foto(c, foto(4000, 1000), "panoramica.jpg")
        paso("Foto panorámica no da 503", r.status_code != 503, f"HTTP {r.status_code} {codigo_error(r)}".strip())

        r = c.post("/api/v1/comidas/texto", json={"texto": "150 g de arroz blanco cocido"})
        paso(
            "Texto → comida (necesita BAM o USDA)",
            r.status_code == 201,
            f"HTTP {r.status_code} {codigo_error(r)}".strip(),
            obligatorio=False,
        )

        catalogo = c.get("/api/v1/actividad/catalogo")
        paso("Catálogo de actividad", catalogo.status_code == 200, f"HTTP {catalogo.status_code}")
        actividades = catalogo.json().get("actividades", []) if catalogo.status_code == 200 else []
        if actividades:
            r = c.post("/api/v1/actividad/calcular", json={"kcal": 300, "codigo": actividades[0]["codigo"]})
            minutos = r.json().get("minutos") if r.status_code == 200 else None
            paso(
                "Cálculo de minutos",
                r.status_code == 200 and bool(minutos),
                f"{minutos} min" if minutos else f"HTTP {r.status_code}",
            )
        else:
            paso("Cálculo de minutos", False, "el catálogo vino vacío")

        r = c.post("/api/v1/asistente", json={"mensaje": "¿Qué cené ayer?"})
        paso("Asistente", r.status_code == 200, f"HTTP {r.status_code}")

    if fallos:
        print(f"\nFallaron {len(fallos)} pasos: {', '.join(fallos)}")
        return 1
    print("\nTodo el flujo local respondió bien.")
    return 0


if __name__ == "__main__":
    sys.exit(main())