"""Agrega alias en español a backend/data/alimentos_fdc.csv usando un diccionario de términos comunes.

No traduce todo el nombre; genera alias buscables en español (keywords/frases comunes).
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "backend" / "data" / "alimentos_fdc.csv"

# Orden importa: frases antes que palabras sueltas.
MAP = [
    ("sweet potato", "camote"),
    ("brown rice", "arroz integral"),
    ("white rice", "arroz blanco"),
    ("ground beef", "carne molida de res"),
    ("beef steak", "bistec de res"),
    ("chicken breast", "pechuga de pollo"),
    ("chicken thigh", "muslo de pollo"),
    ("chicken wing", "ala de pollo"),
    ("pork chop", "chuleta de cerdo"),
    ("pork loin", "lomo de cerdo"),
    ("olive oil", "aceite de oliva"),
    ("vegetable oil", "aceite vegetal"),
    ("cottage cheese", "queso cottage"),
    ("cream cheese", "queso crema"),
    ("sour cream", "crema agria"),
    ("peanut butter", "mantequilla de mani"),
    ("orange juice", "jugo de naranja"),
    ("apple juice", "jugo de manzana"),
    ("tomato sauce", "salsa de tomate"),
    ("black beans", "frijoles negros"),
    ("kidney beans", "frijoles"),
    ("pinto beans", "frijoles"),
    ("green beans", "ejotes"),
    ("bell pepper", "pimiento"),
    ("chili pepper", "chile"),
    ("hot dog", "hot dog"),
    ("ice cream", "helado"),
    ("french fries", "papas fritas"),
    ("potato chips", "papas fritas"),
    ("oatmeal", "avena"),
    ("tuna", "atun"),
    ("salmon", "salmon"),
    ("shrimp", "camaron"),
    ("turkey", "pavo"),
    ("chicken", "pollo"),
    ("beef", "res"),
    ("pork", "cerdo"),
    ("ham", "jamon"),
    ("bacon", "tocino"),
    ("sausage", "salchicha"),
    ("fish", "pescado"),
    ("egg", "huevo"),
    ("milk", "leche"),
    ("yogurt", "yogur"),
    ("cheese", "queso"),
    ("butter", "mantequilla"),
    ("bread", "pan"),
    ("rice", "arroz"),
    ("beans", "frijoles"),
    ("lentils", "lentejas"),
    ("chickpeas", "garbanzos"),
    ("corn", "maiz"),
    ("potato", "papa"),
    ("tomato", "tomate"),
    ("carrot", "zanahoria"),
    ("onion", "cebolla"),
    ("lettuce", "lechuga"),
    ("cucumber", "pepino"),
    ("spinach", "espinaca"),
    ("broccoli", "brocoli"),
    ("avocado", "aguacate"),
    ("banana", "platano"),
    ("apple", "manzana"),
    ("orange", "naranja"),
    ("grape", "uva"),
    ("strawberry", "fresa"),
    ("watermelon", "sandia"),
    ("pineapple", "pina"),
    ("mango", "mango"),
    ("papaya", "papaya"),
    ("pear", "pera"),
    ("peach", "durazno"),
    ("lemon", "limon"),
    ("lime", "limon"),
    ("coconut", "coco"),
    ("almond", "almendra"),
    ("walnut", "nuez"),
    ("peanut", "cacahuate"),
    ("sugar", "azucar"),
    ("honey", "miel"),
    ("salt", "sal"),
    ("water", "agua"),
    ("coffee", "cafe"),
    ("tea", "te"),
    ("juice", "jugo"),
    ("soup", "sopa"),
    ("salad", "ensalada"),
    ("sandwich", "sandwich"),
    ("cake", "pastel"),
    ("cookie", "galleta"),
    ("chocolate", "chocolate"),
    ("pasta", "pasta"),
    ("noodles", "fideos"),
    ("mushroom", "champiñon"),
    ("zucchini", "calabacita"),
    ("squash", "calabaza"),
    ("cabbage", "repollo"),
    ("cauliflower", "coliflor"),
    ("celery", "apio"),
    ("garlic", "ajo"),
    ("pepper", "pimienta"),
    ("cinnamon", "canela"),
    ("oats", "avena"),
    ("wheat", "trigo"),
    ("tortilla", "tortilla"),
    ("yogurt", "yogurt"),
    ("cream", "crema"),
    ("oil", "aceite"),
]


def normalize_alias(s: str) -> str:
    s = s.lower().strip()
    s = re.sub(r"\s+", " ", s)
    return s


def aliases_for(name: str) -> list[str]:
    n = name.lower()
    found: list[str] = []
    for en, es in MAP:
        if en in n:
            alias = normalize_alias(es)
            if alias not in found:
                found.append(alias)
            # useful combined alias for common two-word foods
            if " " in es and es.split()[0] not in found:
                # keep the main noun too (e.g. arroz, jugo)
                pass
    return found[:4]


def main() -> int:
    rows = list(csv.DictReader(CSV.open(encoding="utf-8-sig", newline="")))
    changed = 0
    for row in rows:
        existing = [a.strip() for a in (row.get("alias") or "").split("|") if a.strip()]
        extra = [a for a in aliases_for(row.get("nombre", "")) if a not in existing]
        if extra:
            row["alias"] = "|".join(existing + extra)
            changed += 1
    with CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["nombre", "alias", "kcal_100g", "porcion_tipica_g", "fuente_ref"])
        w.writeheader()
        w.writerows(rows)
    print(f"Filas con alias español agregados: {changed} de {len(rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
