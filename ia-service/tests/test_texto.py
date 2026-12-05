"""Criterios de HU-84 (SCRUM-737) sin red ni GPU: LLM falso, BAM de prueba y USDA simulado con MockTransport."""

import json
import logging

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.errores import TextoNoInterpretable
from app.llm import ErrorLLM, LLMFalso, LLMOpenAI
from app.main import create_app
from app.texto import bam as modulo_bam
from app.texto.busqueda import Buscador
from app.texto.extraccion import extraer_ingredientes
from app.texto.fuentes import AlimentoFuente
from app.texto.usda import CacheUSDA, ClienteUSDA, FuenteNoDisponible, USDADesactivado

from .conftest import CLAVE, esperar_listo

# BAM con el encabezado en la 3.ª fila, decimales con coma y columnas en español (como los archivos reales)
BAM_CSV = """Base de Alimentos de México (prueba);;;;;
;;;;;
Clave;Nombre del alimento;Energía (kcal);Proteína (g);Lípidos totales (g);Hidratos de carbono (g)
001;Tortilla de maíz;218;5,7;2,9;44,6
002;Frijol negro cocido;132;8,9;0,5;23,7
003;Arroz blanco cocido;130;2,7;0,3;28,2
004;Sin energía;;1;1;1
"""


@pytest.fixture
def ruta_bam(tmp_path):
    ruta = tmp_path / "BAM.csv"
    ruta.write_text(BAM_CSV, encoding="latin-1")
    return ruta


def _usda_respuesta(foods):
    return {"foods": foods}


def _food(fdc_id, nombre, kcal=None, prot=1.0, grasa=1.0, carbs=1.0, tipo="SR Legacy"):
    nutrientes = [
        {"nutrientId": 1003, "unitName": "G", "value": prot},
        {"nutrientId": 1004, "unitName": "G", "value": grasa},
        {"nutrientId": 1005, "unitName": "G", "value": carbs},
    ]
    if kcal is not None:
        nutrientes.append({"nutrientId": 1008, "unitName": "KCAL", "value": kcal})
    return {"fdcId": fdc_id, "description": nombre, "dataType": tipo, "foodNutrients": nutrientes}


class USDAFalso:
    def __init__(self, tabla=None, caido=False):
        self.tabla, self.caido, self.consultas = tabla or {}, caido, []

    def buscar(self, consulta, k=8):
        self.consultas.append(consulta)
        if self.caido:
            raise FuenteNoDisponible("caído")
        return self.tabla.get(consulta, [])


# --- T-215: BAM --------------------------------------------------------------------------------------------------
def test_bam_detecta_columnas_y_encabezado(ruta_bam):
    bam = modulo_bam.cargar(ruta_bam)
    assert len(bam) == 3  # la fila sin energía se descarta
    tortilla = bam.alimentos[0]
    assert tortilla == AlimentoFuente("Tortilla de maíz", 218.0, 5.7, 2.9, 44.6, "BAM")
    assert [a.nombre for a in bam.candidatos("frijoles negros cocidos")][0] == "Frijol negro cocido"


def test_bam_excel(tmp_path):
    from openpyxl import Workbook

    libro = Workbook()
    hoja = libro.active
    hoja.append(["Nombre", "Energía kcal", "Proteína", "Grasa total", "Carbohidratos"])
    hoja.append(["Nopal cocido", 15, 1.3, 0.1, 3.0])
    libro.save(tmp_path / "bam.xlsx")
    assert modulo_bam.cargar(tmp_path / "bam.xlsx").alimentos[0].kcal == 15


def test_bam_sin_archivo_queda_vacia(tmp_path):
    assert len(modulo_bam.cargar(tmp_path / "no-existe.xlsx")) == 0


def test_bam_columnas_no_reconocidas_y_manuales(tmp_path):
    ruta = tmp_path / "rara.csv"
    ruta.write_text("Comida,E,P,L,H\nTamal,250,6,12,30\n", encoding="utf-8")
    with pytest.raises(modulo_bam.ErrorBAM):
        modulo_bam.cargar(ruta)
    manuales = {"nombre": "Comida", "kcal": "E", "proteina": "P", "grasa": "L", "carbohidrato": "H"}
    assert modulo_bam.cargar(ruta, manuales).alimentos[0].nombre == "Tamal"


# --- T-216: extracción con validación y reintento ---------------------------------------------------------------
def test_extraccion_valida_con_pydantic():
    llm = LLMFalso()
    items = extraer_ingredientes(llm, "150 g de arroz blanco cocido y 250 ml de jugo de naranja")
    assert [(i.ingrediente, i.gramos, i.gramos_estimados) for i in items] == [
        ("arroz blanco cocido", 150, False),
        ("jugo de naranja", 250, False),
    ]


def test_extraccion_reintenta_una_vez_y_descarta_items_invalidos():
    respuestas = iter(
        [
            "Claro, aquí tienes los alimentos: tacos",  # no es JSON → reintento
            '```json\n{"alimentos": [{"ingrediente": "tortilla", "gramos": 0},'
            ' {"platillo": "2 tacos", "ingrediente": "tortilla de maíz", "ingrediente_en": "tortilla, corn",'
            ' "gramos": 60, "gramos_estimados": true}]}\n```',
        ]
    )
    llm = LLMFalso(lambda s, u: next(respuestas))
    items = extraer_ingredientes(llm, "2 tacos")
    assert [(i.ingrediente, i.gramos) for i in items] == [("tortilla de maíz", 60)]  # el de 0 g se descartó
    assert len(llm.llamadas) == 2 and "no era un JSON válido" in llm.llamadas[1][1]


def test_extraccion_falla_tras_el_reintento():
    llm = LLMFalso(lambda s, u: '{"alimentos": []}')
    with pytest.raises(TextoNoInterpretable):
        extraer_ingredientes(llm, "algo")
    assert len(llm.llamadas) == 2


# --- T-217: USDA con caché ---------------------------------------------------------------------------------------
def _cliente_usda(tmp_path, manejador, reloj=None):
    cache = CacheUSDA(tmp_path / "cache.sqlite3", dias=30, **({"reloj": reloj} if reloj else {}))
    return ClienteUSDA("clave-usda", cache, httpx.Client(transport=httpx.MockTransport(manejador)))


def test_usda_convierte_nutrientes_y_no_pone_la_clave_en_la_url(tmp_path):
    vistas = []

    def manejador(req):
        vistas.append(req)
        return httpx.Response(
            200,
            json=_usda_respuesta(
                [
                    _food(1, "Rice, white, long-grain, regular, enriched, cooked", 130, 2.7, 0.3, 28.2),
                    _food(2, "Rice flour", None, prot=6.0, grasa=1.0, carbs=80.0),  # sin energía → Atwater
                ]
            ),
        )

    usda = _cliente_usda(tmp_path, manejador)
    resultado = usda.buscar("Rice, white, cooked")
    assert resultado[0].kcal == 130 and resultado[0].fuente == "USDA SR Legacy #1"
    assert resultado[1].kcal == 4 * 6 + 9 * 1 + 4 * 80
    assert "clave-usda" not in str(vistas[0].url) and vistas[0].headers["X-Api-Key"] == "clave-usda"
    assert json.loads(vistas[0].content)["dataType"] == ["Foundation", "SR Legacy", "Survey (FNDDS)"]


def test_usda_cache_de_30_dias(tmp_path):
    llamadas = []
    ahora = [1_000_000.0]

    def manejador(req):
        llamadas.append(1)
        return httpx.Response(200, json=_usda_respuesta([_food(1, "Bananas, raw", 89)]))

    usda = _cliente_usda(tmp_path, manejador, reloj=lambda: ahora[0])
    usda.buscar("bananas, raw")
    usda.buscar("Bananas, raw ")  # misma consulta normalizada: sale de la caché
    assert len(llamadas) == 1
    ahora[0] += 29 * 86400
    usda.buscar("bananas, raw")
    assert len(llamadas) == 1
    ahora[0] += 2 * 86400  # 31 días: la entrada venció
    usda.buscar("bananas, raw")
    assert len(llamadas) == 2


@pytest.mark.parametrize("estado", [429, 500, 403])
def test_usda_errores_son_fuente_no_disponible(tmp_path, estado):
    usda = _cliente_usda(tmp_path, lambda req: httpx.Response(estado))
    with pytest.raises(FuenteNoDisponible):
        usda.buscar("algo")


def test_usda_desactivado():
    with pytest.raises(FuenteNoDisponible):
        USDADesactivado().buscar("algo")


# --- Coincidencia: BAM primero, luego USDA; el LLM solo elige ---------------------------------------------------
def test_bam_primero_y_usda_como_respaldo(ruta_bam):
    usda = USDAFalso({"orange juice": [AlimentoFuente("Orange juice, raw", 45, 0.7, 0.2, 10.4, "USDA SR Legacy #9")]})
    buscador = Buscador(LLMFalso(), modulo_bam.cargar(ruta_bam), usda)
    assert buscador.encontrar("arroz blanco cocido", "rice").alimento.fuente == "BAM"
    assert usda.consultas == []  # lo encontró en la BAM: no consultó USDA
    assert buscador.encontrar("jugo de naranja", "orange juice").alimento.fuente == "USDA SR Legacy #9"


def test_si_el_llm_responde_0_no_se_toma_ninguna_opcion(ruta_bam):
    llm = LLMFalso(lambda s, u: '{"opcion": 0}')
    resultado = Buscador(llm, modulo_bam.cargar(ruta_bam), USDAFalso()).encontrar("arroz blanco cocido", "rice")
    assert resultado.alimento is None and resultado.motivo == "sin_coincidencia"


def test_opcion_fuera_de_rango_cuenta_como_ninguna(ruta_bam):
    llm = LLMFalso(lambda s, u: '{"opcion": 99}')
    resultado = Buscador(llm, modulo_bam.cargar(ruta_bam), USDAFalso()).encontrar("arroz", "rice")
    assert resultado.alimento is None


# --- T-218: endpoint ---------------------------------------------------------------------------------------------
@pytest.fixture
def app_texto(tmp_path, ruta_bam):
    settings = Settings(api_keys=[CLAVE], modelo="falso", modelo_dir=tmp_path / "m", bam_path=ruta_bam)
    with TestClient(create_app(settings)) as c:
        esperar_listo(c)
        yield c


def _poner(cliente, **componentes):
    cliente.app.state.estado.componentes.update(componentes)


def _estimar(cliente, texto, auth=True):
    return cliente.post("/v1/texto/estimar", json={"texto": texto}, headers={"X-API-Key": CLAVE} if auth else {})


def test_contrato_y_fuente_por_alimento(app_texto):
    usda = USDAFalso({"jugo de naranja": [AlimentoFuente("Orange juice, raw", 45, 0.7, 0.2, 10.4, "USDA SR #9")]})
    _poner(app_texto, usda=usda)
    r = _estimar(app_texto, "150 g de arroz blanco cocido y 250 ml de jugo de naranja")
    assert r.status_code == 200, r.text
    d = r.json()
    arroz, jugo = d["alimentos"]
    assert arroz["fuente"] == "BAM" and arroz["coincidencia"] == "Arroz blanco cocido"
    assert arroz["kcal"] == 195.0 and arroz["porcion"] == "indicada"  # 130 kcal/100 g × 150 g
    assert jugo["fuente"] == "USDA SR #9" and jugo["kcal"] == 112.5
    assert d["totales"] == {"calorias": 307.5, "masa": 400.0, "grasa": 0.9, "carbohidrato": 68.3, "proteina": 5.9}
    assert d["no_encontrados"] == [] and d["modelo"] == "falso" and isinstance(d["latencia_ms"], int)


def test_lo_no_encontrado_se_reporta_y_no_se_suma(app_texto):
    _poner(app_texto, usda=USDAFalso())
    r = _estimar(app_texto, "100 g de arroz blanco cocido y 50 g de chapulines")
    d = r.json()
    assert r.status_code == 200 and d["totales"]["calorias"] == 130.0
    assert d["no_encontrados"] == [{"ingrediente": "chapulines", "gramos": 50, "motivo": "sin_coincidencia"}]
    assert any("chapulines" in a for a in d["avisos"])


def test_usda_caido_se_reporta_sin_inventar(app_texto):
    _poner(app_texto, usda=USDAFalso(caido=True))
    d = _estimar(app_texto, "100 g de arroz blanco cocido y 50 g de chapulines").json()
    assert d["no_encontrados"][0]["motivo"] == "fuente_no_disponible"


def test_porciones_estimadas_llevan_aviso(app_texto):
    salida = {
        "alimentos": [
            {
                "platillo": "un plato de arroz",
                "ingrediente": "arroz blanco cocido",
                "ingrediente_en": "rice",
                "gramos": 180,
                "gramos_estimados": True,
            }
        ]
    }

    def responder(sistema, usuario):
        return json.dumps(salida) if '"alimentos"' in sistema else '{"opcion": 1}'

    _poner(app_texto, llm=LLMFalso(responder))
    d = _estimar(app_texto, "un plato de arroz").json()
    assert d["alimentos"][0]["porcion"] == "estimada"
    assert any("estimadas" in a for a in d["avisos"])


def test_nada_encontrado_responde_422(app_texto):
    _poner(app_texto, usda=USDAFalso())
    r = _estimar(app_texto, "50 g de chapulines")
    assert r.status_code == 422 and r.json()["error"]["code"] == "FOOD_NOT_FOUND"
    assert r.json()["error"]["details"][0]["ingrediente"] == "chapulines"


def test_texto_sin_alimentos_responde_422(app_texto):
    r = _estimar(app_texto, "hola, ¿cómo estás?")
    assert r.status_code == 422 and r.json()["error"]["code"] == "TEXT_NOT_UNDERSTOOD"


def test_validacion_de_entrada_y_api_key(app_texto):
    assert _estimar(app_texto, "  a ").status_code == 422
    assert _estimar(app_texto, "x" * 501).status_code == 422
    assert _estimar(app_texto, "100 g de arroz", auth=False).status_code == 401


def test_llm_caido_responde_503(app_texto):
    def caido(s, u):
        raise ErrorLLM("sin red")

    _poner(app_texto, llm=LLMFalso(caido))
    r = _estimar(app_texto, "100 g de arroz blanco cocido")
    assert r.status_code == 503 and r.json()["error"]["code"] == "MODEL_NOT_READY"


def test_el_texto_del_usuario_no_aparece_en_los_logs(app_texto, caplog):
    _poner(app_texto, usda=USDAFalso())
    with caplog.at_level(logging.DEBUG):
        _estimar(app_texto, "100 g de arroz blanco cocido y 30 g de secreto-personal")
    assert "secreto-personal" not in caplog.text


# --- Cliente OpenAI-compatible (Ollama / vLLM) -------------------------------------------------------------------
def test_llm_openai_envia_temperatura_0_y_quita_think():
    vistas = []

    def manejador(req):
        vistas.append(json.loads(req.content))
        contenido = '<think>razonando…</think>{"opcion": 2}'
        return httpx.Response(200, json={"choices": [{"message": {"content": contenido}}]})

    llm = LLMOpenAI(
        "http://ollama:11434/v1/", "qwen3:4b", cliente=httpx.Client(transport=httpx.MockTransport(manejador))
    )
    assert llm.completar("sistema", "usuario", 30) == '{"opcion": 2}'
    assert vistas[0]["temperature"] == 0 and vistas[0]["max_tokens"] == 30 and vistas[0]["model"] == "qwen3:4b"


@pytest.mark.parametrize("respuesta", [httpx.Response(500), httpx.Response(200, json={"sin": "choices"})])
def test_llm_openai_errores(respuesta):
    llm = LLMOpenAI("http://x/v1", "m", cliente=httpx.Client(transport=httpx.MockTransport(lambda r: respuesta)))
    with pytest.raises(ErrorLLM):
        llm.completar("s", "u")
