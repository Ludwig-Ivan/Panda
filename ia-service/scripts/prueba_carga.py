"""Prueba de carga del servicio de IA (T-229, HU-87): N usuarios simultáneos y latencia p50/p95/p99.

    python scripts/prueba_carga.py --url http://localhost:8100 --api-key "$IA_KEY" --usuarios 10 --duracion 60
    python scripts/prueba_carga.py ... --ruta actividad      # /v1/actividad/calcular (sin modelo)
    python scripts/prueba_carga.py ... --foto platillo.jpg   # foto propia; si no, una imagen sintética de 800×600

Cada usuario envía una petición, espera la respuesta y envía la siguiente (sin pausa): es el peor caso para 10
personas usando la app a la vez. Guarda el resultado en reports/carga_<ruta>.json y .md.
"""

import argparse
import asyncio
import io
import json
import statistics
import time
from pathlib import Path

import httpx
from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent


def percentil(valores: list[float], p: float) -> float:
    if not valores:
        return 0.0
    ordenados = sorted(valores)
    k = (len(ordenados) - 1) * p / 100
    i = int(k)
    return ordenados[i] + (ordenados[min(i + 1, len(ordenados) - 1)] - ordenados[i]) * (k - i)


def foto_sintetica() -> bytes:
    buffer = io.BytesIO()
    Image.effect_noise((800, 600), 64).convert("RGB").save(buffer, "JPEG", quality=85)
    return buffer.getvalue()


def peticion(ruta: str, foto: bytes) -> dict:
    if ruta == "vision":
        return {"method": "POST", "url": "/v1/vision/estimar", "files": {"foto": ("p.jpg", foto, "image/jpeg")}}
    if ruta == "actividad":
        cuerpo = {"kcal": 500, "peso_kg": 70, "edad": 30, "codigo": "1719060", "neto": True}
        return {"method": "POST", "url": "/v1/actividad/calcular", "json": cuerpo}
    return {"method": "POST", "url": "/v1/texto/estimar", "json": {"texto": "150 g de arroz blanco cocido"}}


async def usuario(cliente: httpx.AsyncClient, fin: float, args: dict, muestras: list) -> None:
    while time.monotonic() < fin:
        inicio = time.monotonic()
        try:
            r = await cliente.request(**args)
            status = r.status_code
        except httpx.HTTPError as exc:
            status = type(exc).__name__
        muestras.append((time.monotonic() - inicio, status))


async def correr(url: str, api_key: str, usuarios: int, duracion: float, ruta: str, foto: bytes) -> dict:
    muestras: list[tuple[float, int | str]] = []
    limites = httpx.Limits(max_connections=usuarios)
    async with httpx.AsyncClient(base_url=url, headers={"X-API-Key": api_key}, timeout=120, limits=limites) as c:
        r = await c.get("/ready")
        if r.status_code != 200:
            raise SystemExit(f"/ready respondió {r.status_code}: {r.text}")
        args = peticion(ruta, foto)
        await c.request(**args)  # calentamiento: la primera inferencia es más lenta
        inicio = time.monotonic()
        await asyncio.gather(*(usuario(c, inicio + duracion, args, muestras) for _ in range(usuarios)))
        total_s = time.monotonic() - inicio
    ok = [d for d, s in muestras if s == 200]
    errores = len(muestras) - len(ok)
    return {
        "ruta": ruta,
        "usuarios": usuarios,
        "duracion_s": round(total_s, 1),
        "peticiones": len(muestras),
        "por_segundo": round(len(muestras) / total_s, 2),
        "errores": errores,
        "pct_errores": round(errores / len(muestras) * 100, 2) if muestras else 0.0,
        "p50_ms": round(percentil(ok, 50) * 1000),
        "p95_ms": round(percentil(ok, 95) * 1000),
        "p99_ms": round(percentil(ok, 99) * 1000),
        "media_ms": round(statistics.mean(ok) * 1000) if ok else 0,
        "status": {str(s): sum(1 for _, x in muestras if x == s) for s in {x for _, x in muestras}},
    }


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--url", default="http://localhost:8100")
    p.add_argument("--api-key", required=True)
    p.add_argument("--usuarios", type=int, default=10)
    p.add_argument("--duracion", type=float, default=60)
    p.add_argument("--ruta", choices=["vision", "actividad", "texto"], default="vision")
    p.add_argument("--foto", type=Path)
    p.add_argument("--etiqueta", default="", help="Texto libre para el reporte, p. ej. 'CPU 2 vCPU'")
    args = p.parse_args()

    foto = args.foto.read_bytes() if args.foto else foto_sintetica()
    resultado = asyncio.run(correr(args.url, args.api_key, args.usuarios, args.duracion, args.ruta, foto))
    resultado["etiqueta"] = args.etiqueta
    salida = RAIZ / "reports" / f"carga_{args.ruta}"
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.with_suffix(".json").write_text(json.dumps(resultado, indent=2, ensure_ascii=False), encoding="utf-8")
    filas = "\n".join(f"| {k} | {v} |" for k, v in resultado.items())
    encabezado = f"# Prueba de carga ({args.ruta})\n\n| Métrica | Valor |\n|---|---|\n"
    salida.with_suffix(".md").write_text(encabezado + filas + "\n", encoding="utf-8")
    print(json.dumps(resultado, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
