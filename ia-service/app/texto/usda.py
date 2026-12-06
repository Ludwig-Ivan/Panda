"""Búsqueda en USDA FoodData Central con caché de 30 días (T-217, port de `buscar_usda` del notebook).

- Solo Foundation, SR Legacy y Survey (FNDDS): sin productos de marca.
- La clave va en el header X-Api-Key, no en la URL, para que nunca aparezca en los logs.
- La caché es SQLite en disco: sobrevive a reinicios y no repite consultas a la API (que limita las peticiones).
- Si USDA no responde, se lanza FuenteNoDisponible y el ingrediente se reporta como no encontrado: nunca se inventa.
"""

import json
import sqlite3
import threading
import time
from pathlib import Path

import httpx
from rapidfuzz import fuzz

from .fuentes import AlimentoFuente

URL_BUSQUEDA = "https://api.nal.usda.gov/fdc/v1/foods/search"
TIPOS = ["Foundation", "SR Legacy", "Survey (FNDDS)"]


class FuenteNoDisponible(RuntimeError):
    """USDA no respondió o rechazó la consulta (red, 429, 5xx, clave inválida)."""


class CacheUSDA:
    def __init__(self, ruta: Path | str, dias: int = 30, reloj=time.time):
        self.ruta, self.ttl_s, self.reloj = str(ruta), dias * 86400, reloj
        if self.ruta != ":memory:":
            Path(self.ruta).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._con = sqlite3.connect(self.ruta, check_same_thread=False)
        self._con.execute("CREATE TABLE IF NOT EXISTS usda (consulta TEXT PRIMARY KEY, guardado REAL, datos TEXT)")
        self._con.commit()

    def obtener(self, consulta: str) -> list[AlimentoFuente] | None:
        with self._lock:
            fila = self._con.execute("SELECT guardado, datos FROM usda WHERE consulta = ?", (consulta,)).fetchone()
        if fila is None or self.reloj() - fila[0] > self.ttl_s:
            return None
        return [AlimentoFuente(**d) for d in json.loads(fila[1])]

    def guardar(self, consulta: str, alimentos: list[AlimentoFuente]) -> None:
        datos = json.dumps([a.__dict__ for a in alimentos], ensure_ascii=False)
        with self._lock:
            self._con.execute(
                "INSERT OR REPLACE INTO usda (consulta, guardado, datos) VALUES (?, ?, ?)",
                (consulta, self.reloj(), datos),
            )
            self._con.commit()


def _nutriente(nutrientes: list[dict], ids: set[int], nombres: list[str]) -> float | None:
    for n in nutrientes:
        if n.get("nutrientId") in ids and str(n.get("unitName", "")).upper() in ("KCAL", "G"):
            return float(n.get("value") or 0)
    for n in nutrientes:
        nombre = str(n.get("nutrientName", "")).lower()
        if any(x in nombre for x in nombres) and str(n.get("unitName", "")).upper() in ("KCAL", "G"):
            return float(n.get("value") or 0)
    return None


def convertir(alimento: dict) -> AlimentoFuente:
    nut = alimento.get("foodNutrients", [])
    proteina = _nutriente(nut, {1003}, ["protein"]) or 0.0
    grasa = _nutriente(nut, {1004}, ["total lipid"]) or 0.0
    carbohidrato = _nutriente(nut, {1005}, ["carbohydrate, by difference"]) or 0.0
    kcal = _nutriente(nut, {1008, 2047, 2048}, ["energy"])
    if kcal is None:  # sin energía reportada: factores de Atwater 4-9-4
        kcal = 4 * proteina + 9 * grasa + 4 * carbohidrato
    return AlimentoFuente(
        nombre=alimento.get("description", ""),
        kcal=kcal,
        proteina=proteina,
        grasa=grasa,
        carbohidrato=carbohidrato,
        fuente=f"USDA {alimento.get('dataType', '')} #{alimento.get('fdcId', '')}",
    )


class ClienteUSDA:
    def __init__(
        self,
        api_key: str,
        cache: CacheUSDA,
        cliente: httpx.Client | None = None,
        timeout_s: float = 10.0,
    ):
        self.cache = cache
        self._cliente = cliente or httpx.Client(timeout=timeout_s)
        self._cabeceras = {"X-Api-Key": api_key}

    def buscar(self, consulta: str, k: int = 8) -> list[AlimentoFuente]:
        consulta = consulta.strip().lower()
        guardado = self.cache.obtener(consulta)
        if guardado is not None:
            return guardado
        try:
            r = self._cliente.post(
                URL_BUSQUEDA,
                headers=self._cabeceras,
                json={"query": consulta, "dataType": TIPOS, "pageSize": 25},
            )
            r.raise_for_status()
            alimentos = [convertir(a) for a in r.json().get("foods", [])]
        except (httpx.HTTPError, ValueError) as exc:
            raise FuenteNoDisponible(f"USDA no respondió: {type(exc).__name__}") from exc
        alimentos.sort(key=lambda a: -fuzz.token_set_ratio(consulta, a.nombre.lower()))
        alimentos = alimentos[:k]
        self.cache.guardar(consulta, alimentos)
        return alimentos


class USDADesactivado:
    """Sin IA_USDA_API_KEY: no hay respaldo y todo lo que no esté en la BAM se reporta como no encontrado."""

    def buscar(self, consulta: str, k: int = 8) -> list[AlimentoFuente]:
        raise FuenteNoDisponible("USDA no está configurado (falta IA_USDA_API_KEY)")
