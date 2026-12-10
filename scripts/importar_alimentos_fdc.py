"""Genera backend/data/alimentos_fdc.csv desde datasets CSV de USDA FoodData Central.

Uso:
  python scripts/importar_alimentos_fdc.py <dir_foundation_csv> [<dir_sr_legacy_csv> ...]

Cada argumento es la carpeta que contiene food.csv, food_nutrient.csv, nutrient.csv, etc.
Descarga los datasets desde: https://fdc.nal.usda.gov/download-datasets

Salida: backend/data/alimentos_fdc.csv (formato esperado por cargar_catalogos).
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "backend" / "data" / "alimentos_fdc.csv"
ENERGY_NUTRIENT_IDS = {"1008", "2047", "2048"}  # kcal


def _read(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _pick_energy(nutrients: list[dict[str, str]]) -> float | None:
    # prefer 1008, then 2047/2048
    by_id = {n["nutrient_id"]: n for n in nutrients if n.get("nutrient_id") in ENERGY_NUTRIENT_IDS}
    for nid in ("1008", "2047", "2048"):
        row = by_id.get(nid)
        if row and row.get("amount"):
            try:
                return float(row["amount"])
            except ValueError:
                pass
    return None


def _pick_portion(portions: list[dict[str, str]]) -> str:
    # prefer a portion with gram_weight and amount close to household serving
    best = None
    for p in portions:
        gw = p.get("gram_weight") or ""
        try:
            g = float(gw)
        except ValueError:
            continue
        if g < 1 or g > 2000:
            continue
        # prefer portions with modifier/description
        score = 0
        if (p.get("modifier") or "").strip():
            score += 2
        if (p.get("portion_description") or "").strip():
            score += 1
        # prefer common serving sizes
        if 20 <= g <= 350:
            score += 1
        cand = (score, -abs(g - 100), g)
        if best is None or cand > best[0]:
            best = (cand, g)
    return str(int(best[1])) if best and best[1].is_integer() else (str(best[1]) if best else "")


def load_dataset(directory: Path) -> list[dict[str, str]]:
    foods = {r["fdc_id"]: r for r in _read(directory / "food.csv")}
    # determine which ids are the "main" foods for this dataset
    if (directory / "foundation_food.csv").exists():
        keep_ids = {r["fdc_id"] for r in _read(directory / "foundation_food.csv")}
    elif (directory / "sr_legacy_food.csv").exists():
        keep_ids = {r["fdc_id"] for r in _read(directory / "sr_legacy_food.csv")}
    elif (directory / "survey_food.csv").exists():
        keep_ids = {r["fdc_id"] for r in _read(directory / "survey_food.csv")}
    else:
        # fallback: all foods
        keep_ids = set(foods.keys())

    nutrients_by_food: dict[str, list[dict[str, str]]] = {}
    with (directory / "food_nutrient.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            fid = row.get("fdc_id")
            if fid in keep_ids and row.get("nutrient_id") in ENERGY_NUTRIENT_IDS:
                nutrients_by_food.setdefault(fid, []).append(row)

    portions_by_food: dict[str, list[dict[str, str]]] = {}
    portion_path = directory / "food_portion.csv"
    if portion_path.exists():
        with portion_path.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                fid = row.get("fdc_id")
                if fid in keep_ids:
                    portions_by_food.setdefault(fid, []).append(row)

    rows: list[dict[str, str]] = []
    for fid in keep_ids:
        food = foods.get(fid)
        if not food:
            continue
        name = (food.get("description") or "").strip()
        if not name:
            continue
        if len(name) > 100:
            name = name[:97].rstrip() + "..."
        kcal = _pick_energy(nutrients_by_food.get(fid, []))
        if kcal is None:
            continue
        # kcal in FDC is per 100g already
        kcal = max(0.0, min(900.0, round(kcal, 2)))
        portion = _pick_portion(portions_by_food.get(fid, []))
        rows.append(
            {
                "nombre": name,
                "alias": "",
                "kcal_100g": str(kcal).rstrip("0").rstrip("."),
                "porcion_tipica_g": portion,
                "fuente_ref": f"fdc:{fid}",
            }
        )
    return rows


def main() -> int:
    dirs = [Path(a) for a in sys.argv[1:]]
    if not dirs:
        print("Uso: python scripts/importar_alimentos_fdc.py <dir_csv_fdc> [...]")
        return 2

    seen: set[str] = set()
    out_rows: list[dict[str, str]] = []
    for d in dirs:
        rows = load_dataset(d)
        added = 0
        for row in rows:
            key = row["nombre"].strip().lower()
            if key in seen:
                continue
            seen.add(key)
            out_rows.append(row)
            added += 1
        print(f"{d.name}: {len(rows)} alimentos con kcal, {added} nuevos")

    out_rows.sort(key=lambda r: r["nombre"].lower())
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["nombre", "alias", "kcal_100g", "porcion_tipica_g", "fuente_ref"])
        w.writeheader()
        w.writerows(out_rows)
    print(f"Escrito: {OUT} ({len(out_rows)} filas)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
