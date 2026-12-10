"""Sincroniza/valida backend/data/actividades_met.csv contra los compendios IA (fuente canónica).

Fuente canónica:
- ia-service/data/compendio_adultos_2024.csv      (MET adulto)
- ia-service/data/compendio_adultos_mayores_2024.csv (MET 60+)

Uso:
  python scripts/sincronizar_actividades_met.py --check   # falla si hay desalineación
  python scripts/sincronizar_actividades_met.py --write   # actualiza met/met_60 en backend CSV

No toca nombre/intensidad (curaduría de producto); solo valida/sincroniza METs por codigo_compendium.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND_CSV = ROOT / "backend" / "data" / "actividades_met.csv"
ADULTOS_CSV = ROOT / "ia-service" / "data" / "compendio_adultos_2024.csv"
MAYORES_CSV = ROOT / "ia-service" / "data" / "compendio_adultos_mayores_2024.csv"


def _leer(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _indice(rows: list[dict[str, str]], key: str = "codigo") -> dict[str, dict[str, str]]:
    return {r[key]: r for r in rows}


def main() -> int:
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="Valida alineación (exit 1 si difiere)")
    mode.add_argument("--write", action="store_true", help="Escribe met/met_60 desde compendios")
    args = parser.parse_args()

    backend = _leer(BACKEND_CSV)
    adultos = _indice(_leer(ADULTOS_CSV))
    mayores = _indice(_leer(MAYORES_CSV))

    problemas: list[str] = []
    cambios = 0
    for row in backend:
        code = row["codigo_compendium"]
        adulto = adultos.get(code)
        mayor = mayores.get(code)
        if adulto is None:
            problemas.append(f"{code}: no existe en compendio adultos")
            continue
        if mayor is None:
            problemas.append(f"{code}: no existe en compendio adultos mayores")
            continue
        met_esperado = str(float(adulto["met"]))
        met60_esperado = str(float(mayor["met"]))
        met_actual = str(float(row["met"]))
        met60_actual = str(float(row["met_60"]))
        if met_actual != met_esperado or met60_actual != met60_esperado:
            problemas.append(
                f"{code} ({row['nombre']}): backend met/met_60={met_actual}/{met60_actual} "
                f"!= compendios {met_esperado}/{met60_esperado}"
            )
            row["met"] = met_esperado
            row["met_60"] = met60_esperado
            cambios += 1

    if args.check:
        if problemas:
            print("Desalineación detectada (fuente canónica: ia-service/data/compendio_*):")
            for p in problemas:
                print(f" - {p}")
            return 1
        print(f"OK: {len(backend)} actividades alineadas con compendios IA.")
        return 0

    if cambios:
        with BACKEND_CSV.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(backend[0].keys()))
            writer.writeheader()
            writer.writerows(backend)
        print(f"Actualizadas {cambios} filas en {BACKEND_CSV.relative_to(ROOT)}.")
    else:
        print(f"Sin cambios: {len(backend)} actividades ya alineadas.")

    missing = [p for p in problemas if "no existe" in p]
    if missing:
        print("Avisos:")
        for p in missing:
            print(f" - {p}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
