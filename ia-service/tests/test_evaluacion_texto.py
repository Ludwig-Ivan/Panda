"""T-219: el conjunto tiene 30 descripciones válidas y las métricas se calculan bien (sin red)."""

import importlib.util
import json

from app.config import RAIZ
from app.texto.esquemas import EntradaTexto
from app.texto.fuentes import AlimentoFuente

_spec = importlib.util.spec_from_file_location("evaluar_texto", RAIZ / "scripts" / "evaluar_texto.py")
evaluar = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(evaluar)


def test_conjunto_de_30_descripciones():
    casos = json.loads((RAIZ / "data" / "evaluacion_texto.json").read_text(encoding="utf-8"))["casos"]
    assert len(casos) == 30 and len({c["id"] for c in casos}) == 30
    for c in casos:
        EntradaTexto(texto=c["texto"])  # todas pasan la validación del endpoint
        assert c["porcion"] in ("indicada", "estimada") and c["referencia"]
        assert all(r["usda"] and r["gramos"] > 0 for r in c["referencia"])


class USDAFijo:
    def buscar(self, consulta, k=8):
        return [
            AlimentoFuente("Bananas, raw, ripe", 90, 1, 0, 23, "USDA"),
            AlimentoFuente("Bananas, raw", 89, 1, 0, 23, "USDA"),
        ]


def test_referencia_prefiere_la_descripcion_exacta():
    total, avisos = evaluar.kcal_referencia(USDAFijo(), [{"usda": "Bananas, raw", "gramos": 200}])
    assert total == 178 and avisos == []
    total, avisos = evaluar.kcal_referencia(USDAFijo(), [{"usda": "Plantains", "gramos": 100}])
    assert total == 90 and "aproximada" in avisos[0]


def test_metricas():
    rs = [
        evaluar.ResultadoCaso(1, "a", "indicada", 100, 110, 0, 100),
        evaluar.ResultadoCaso(2, "b", "indicada", 200, 150, 1, 300),
        evaluar.ResultadoCaso(3, "c", "estimada", 100, None, 0, 200, "FOOD_NOT_FOUND"),
    ]
    r = evaluar.resumen(rs)
    assert r["mape_kcal"] == 17.5 and r["mape_indicada"] == 17.5 and r["mape_estimada"] is None
    assert r["dentro_del_20"] == 50.0 and r["casos_con_no_encontrados"] == 1
    assert r["latencia_p50_ms"] == 200 and r["con_respuesta"] == 2
    assert "| 3 | c | estimada | 100 | — | — | 0 | FOOD_NOT_FOUND |" in evaluar.reporte_md(rs, {"modelo": "m"}, [])
