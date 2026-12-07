"""Evaluación de /v1/texto/estimar con 30 descripciones (T-219, criterio de HU-84).

Necesita el servicio corriendo con el LLM real (IA_LLM=openai o transformers) y una clave de USDA:

    python scripts/evaluar_texto.py --url http://localhost:8100 --api-key "$IA_KEY" --usda-key "$USDA_KEY"

Para cada caso: kcal de referencia = Σ (kcal/100 g del alimento USDA indicado × gramos / 100), resuelto en USDA al
correr. Se reporta el error absoluto porcentual (APE) por caso, el MAPE global y por tipo de porción, los
ingredientes no encontrados y la latencia p50/p95. El reporte se guarda en reports/evaluacion_texto.md.
"""

import argparse
import json
import statistics
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from app.texto.usda import CacheUSDA, ClienteUSDA  # noqa: E402


@dataclass
class ResultadoCaso:
    id: int
    texto: str
    porcion: str
    kcal_ref: float
    kcal_est: float | None
    no_encontrados: int
    latencia_ms: int
    error: str | None = None

    @property
    def ape(self) -> float | None:
        if self.kcal_est is None or self.kcal_ref <= 0:
            return None
        return abs(self.kcal_est - self.kcal_ref) / self.kcal_ref * 100


def percentil(valores: list[float], p: float) -> float:
    if not valores:
        return 0.0
    ordenados = sorted(valores)
    k = (len(ordenados) - 1) * p / 100
    i, f = int(k), k - int(k)
    return ordenados[i] + (ordenados[min(i + 1, len(ordenados) - 1)] - ordenados[i]) * f


def kcal_referencia(usda, referencia: list[dict]) -> tuple[float, list[str]]:
    """Suma las kcal de la referencia. Prefiere la descripción exacta; si no aparece, toma la más parecida y avisa."""
    total, avisos = 0.0, []
    for r in referencia:
        candidatos = usda.buscar(r["usda"], k=25)
        exacto = next((c for c in candidatos if c.nombre.lower() == r["usda"].lower()), None)
        elegido = exacto or (candidatos[0] if candidatos else None)
        if elegido is None:
            raise RuntimeError(f"USDA no devolvió nada para la referencia «{r['usda']}»")
        if exacto is None:
            avisos.append(f"referencia aproximada: «{r['usda']}» → «{elegido.nombre}»")
        total += elegido.kcal * r["gramos"] / 100
    return total, avisos


def resumen(resultados: list[ResultadoCaso]) -> dict:
    def mape(rs):
        apes = [r.ape for r in rs if r.ape is not None]
        return round(statistics.mean(apes), 1) if apes else None

    apes = [r.ape for r in resultados if r.ape is not None]
    latencias = [r.latencia_ms for r in resultados if r.error is None]
    return {
        "casos": len(resultados),
        "con_respuesta": len(apes),
        "mape_kcal": mape(resultados),
        "mape_indicada": mape([r for r in resultados if r.porcion == "indicada"]),
        "mape_estimada": mape([r for r in resultados if r.porcion == "estimada"]),
        "dentro_del_20": round(sum(a <= 20 for a in apes) / len(apes) * 100, 1) if apes else None,
        "casos_con_no_encontrados": sum(r.no_encontrados > 0 for r in resultados),
        "latencia_p50_ms": round(percentil(latencias, 50)),
        "latencia_p95_ms": round(percentil(latencias, 95)),
    }


def reporte_md(resultados: list[ResultadoCaso], datos: dict, avisos: list[str]) -> str:
    filas = [
        f"| {r.id} | {r.texto} | {r.porcion} | {r.kcal_ref:.0f} | "
        f"{'—' if r.kcal_est is None else f'{r.kcal_est:.0f}'} | "
        f"{'—' if r.ape is None else f'{r.ape:.1f} %'} | {r.no_encontrados} | {r.error or ''} |"
        for r in resultados
    ]
    lineas = [
        "# Evaluación de la estimación por texto (T-219)",
        "",
        f"Fecha: {time.strftime('%Y-%m-%d %H:%M')} · Modelo: {datos.get('modelo', '?')}",
        "",
        "| Métrica | Valor |",
        "|---|---|",
        *[f"| {k} | {v} |" for k, v in datos.items() if k != "modelo"],
        "",
        "| # | Descripción | Porción | kcal ref. | kcal est. | APE | No encontrados | Error |",
        "|---|---|---|---|---|---|---|---|",
        *filas,
    ]
    if avisos:
        lineas += ["", "## Avisos", "", *[f"- {a}" for a in avisos]]
    return "\n".join(lineas) + "\n"


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--url", default="http://localhost:8100")
    p.add_argument("--api-key", required=True)
    p.add_argument("--usda-key", required=True)
    p.add_argument("--casos", default=str(RAIZ / "data" / "evaluacion_texto.json"))
    p.add_argument("--salida", default=str(RAIZ / "reports" / "evaluacion_texto.md"))
    args = p.parse_args()

    casos = json.loads(Path(args.casos).read_text(encoding="utf-8"))["casos"]
    usda = ClienteUSDA(args.usda_key, CacheUSDA(RAIZ / ".cache" / "usda_eval.sqlite3"))
    cliente = httpx.Client(base_url=args.url, headers={"X-API-Key": args.api_key}, timeout=120)

    resultados, avisos, modelo = [], [], "?"
    for caso in casos:
        ref, aviso_ref = kcal_referencia(usda, caso["referencia"])
        avisos += [f"caso {caso['id']}: {a}" for a in aviso_ref]
        inicio = time.monotonic()
        r = cliente.post("/v1/texto/estimar", json={"texto": caso["texto"]})
        latencia = round((time.monotonic() - inicio) * 1000)
        if r.status_code == 200:
            d = r.json()
            modelo = d["modelo"]
            res = ResultadoCaso(
                caso["id"],
                caso["texto"],
                caso["porcion"],
                ref,
                d["totales"]["calorias"],
                len(d["no_encontrados"]),
                latencia,
            )
        else:
            codigo = r.json().get("error", {}).get("code", str(r.status_code))
            res = ResultadoCaso(caso["id"], caso["texto"], caso["porcion"], ref, None, 0, latencia, codigo)
        resultados.append(res)
        print(f"{res.id:>2} {res.texto[:50]:<50} ref {ref:6.0f}  est {res.kcal_est or 0:6.0f}  {res.error or ''}")

    datos = {"modelo": modelo, **resumen(resultados)}
    salida = Path(args.salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(reporte_md(resultados, datos, avisos), encoding="utf-8")
    print(json.dumps(datos, ensure_ascii=False, indent=2))
    print(f"Reporte: {salida}")


if __name__ == "__main__":
    main()
