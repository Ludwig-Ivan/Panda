"""Carga de la BAM y detección de columnas (T-215, port de la celda 10B.2).

El archivo puede ser Excel o CSV y su encabezado no siempre está en la primera fila: se revisan las primeras 20
filas y se toma la que reconoce más columnas. Si la detección falla en un archivo nuevo, las columnas se indican a
mano con IA_BAM_COLUMNAS (JSON), por ejemplo {"nombre": "Nombre del alimento", "kcal": "Energía (kcal)"}.

Sin archivo, la BAM queda vacía y todo se busca en USDA (igual que el notebook).
"""

import csv
import io
import logging
from dataclasses import dataclass, field
from pathlib import Path

from rapidfuzz import fuzz, process

from .fuentes import AlimentoFuente, normalizar

log = logging.getLogger("ia.texto.bam")

# Palabras clave de cada columna (en orden de preferencia) y palabras que la descartan.
COLUMNAS_BUSCADAS: dict[str, tuple[list[str], list[str]]] = {
    "nombre": (
        ["nombre del alimento", "nombre", "alimento", "descripcion", "food name"],
        ["ingles", "english", "cientific", "codigo", "clave", "grupo", "id"],
    ),
    "kcal": (["enerc kcal", "energia kcal", "kcal", "energia"], ["kj", "kilojoul"]),
    "proteina": (["procnt", "proteina", "protein"], ["animal", "vegetal"]),
    "grasa": (
        ["fat ", "lipidos totales", "lipidos", "grasa total", "grasa", "fat"],
        ["acido", "satur", "trans", "mono", "poli", "colesterol"],
    ),
    "carbohidrato": (
        [
            "chocdf",
            "carbohidratos totales",
            "hidratos de carbono totales",
            "choavldf",
            "carbohidratos",
            "hidratos de carbono",
            "carbohydrate",
        ],
        ["fibra", "azucar"],
    ),
}
FILAS_BUSQUEDA_ENCABEZADO = 20


class ErrorBAM(ValueError):
    """El archivo existe pero no se reconocieron sus columnas."""


def detectar_columnas(columnas: list[str], manuales: dict[str, str] | None = None) -> dict[str, str]:
    norm = {c: " " + normalizar(c) + " " for c in columnas}
    elegidas: dict[str, str] = {}
    for campo, (claves, excluir) in COLUMNAS_BUSCADAS.items():
        for clave in claves:
            hits = [
                c
                for c in columnas
                if f" {clave}" in norm[c]
                and c not in elegidas.values()
                and not any(f" {e}" in norm[c] for e in excluir)
            ]
            if hits:
                elegidas[campo] = hits[0]
                break
    elegidas.update({k: v for k, v in (manuales or {}).items() if v in columnas})
    return elegidas


def _numero(valor) -> float | None:
    if valor is None:
        return None
    texto = str(valor).replace(",", ".").strip()
    try:
        return float(texto)
    except ValueError:
        return None


def _leer_filas(ruta: Path) -> list[list]:
    if ruta.suffix.lower() in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook

        libro = load_workbook(ruta, read_only=True, data_only=True)
        try:
            hojas = [list(hoja.iter_rows(values_only=True)) for hoja in libro.worksheets]
        finally:
            libro.close()
        return max(hojas, key=len) if hojas else []  # la hoja con más filas
    crudo = ruta.read_bytes()
    for codificacion in ("utf-8-sig", "latin-1"):
        try:
            texto = crudo.decode(codificacion)
            break
        except UnicodeDecodeError:
            continue
    try:
        dialecto = csv.Sniffer().sniff(texto[:4096], delimiters=",;\t|")
    except csv.Error:
        dialecto = csv.excel
    return list(csv.reader(io.StringIO(texto), dialecto))


@dataclass
class BAM:
    alimentos: list[AlimentoFuente] = field(default_factory=list)
    _nombres_norm: list[str] = field(default_factory=list, repr=False)

    def __post_init__(self):
        self._nombres_norm = [normalizar(a.nombre) for a in self.alimentos]

    def __len__(self) -> int:
        return len(self.alimentos)

    def candidatos(self, nombre: str, k: int = 8, minimo: float = 55) -> list[AlimentoFuente]:
        """Los k nombres más parecidos (token_set_ratio ≥ mínimo), como `candidatos_bam` del notebook."""
        if not self.alimentos:
            return []
        hits = process.extract(normalizar(nombre), self._nombres_norm, scorer=fuzz.token_set_ratio, limit=k)
        return [self.alimentos[i] for _, puntaje, i in hits if puntaje >= minimo]


def cargar(ruta: Path | None, columnas_manuales: dict[str, str] | None = None) -> BAM:
    if ruta is None or not Path(ruta).is_file():
        log.warning("bam_no_encontrada: se usará solo USDA")
        return BAM()
    filas = _leer_filas(Path(ruta))
    mejor: dict[str, str] = {}
    fila_encabezado = 0
    for i, fila in enumerate(filas[:FILAS_BUSQUEDA_ENCABEZADO]):
        detectadas = detectar_columnas([str(x) for x in fila], columnas_manuales)
        if len(detectadas) > len(mejor):
            mejor, fila_encabezado = detectadas, i
    faltan = [c for c in COLUMNAS_BUSCADAS if c not in mejor]
    if faltan:
        encabezados = [str(x) for x in filas[fila_encabezado]] if filas else []
        raise ErrorBAM(f"No reconocí las columnas {faltan}. Columnas del archivo: {encabezados}. Usa IA_BAM_COLUMNAS.")

    encabezado = [str(x) for x in filas[fila_encabezado]]
    indice = {campo: encabezado.index(columna) for campo, columna in mejor.items()}
    alimentos = []
    for fila in filas[fila_encabezado + 1 :]:
        celdas = list(fila) + [None] * (len(encabezado) - len(fila))
        nombre = str(celdas[indice["nombre"]] or "").strip()
        kcal = _numero(celdas[indice["kcal"]])
        if not nombre or nombre.lower() == "nan" or kcal is None:
            continue
        macros = {c: _numero(celdas[indice[c]]) or 0.0 for c in ("proteina", "grasa", "carbohidrato")}
        alimentos.append(AlimentoFuente(nombre=nombre, kcal=kcal, fuente="BAM", **macros))
    log.info("bam_cargada alimentos=%d fila_encabezado=%d", len(alimentos), fila_encabezado + 1)
    return BAM(alimentos)
