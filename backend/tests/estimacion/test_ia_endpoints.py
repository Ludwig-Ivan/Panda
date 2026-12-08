"""HU-86 (SCRUM-739) y HU-63 (SCRUM-457) del lado del backend, con el servicio de IA simulado (sin red)."""

import json
from datetime import timedelta
from decimal import Decimal

import httpx
import pytest
from django.utils import timezone

from panda.comidas.models import Comida, OrigenComida
from panda.estimacion import ia_cliente

RESPUESTA_TEXTO = {
    "modelo": "qwen3:4b-instruct-2507-q4_K_M",
    "alimentos": [
        {
            "platillo": "150 g de arroz blanco cocido",
            "ingrediente": "arroz blanco cocido",
            "gramos": 150,
            "porcion": "indicada",
            "coincidencia": "Arroz blanco cocido",
            "fuente": "BAM",
            "kcal": 195.0,
            "proteina": 4.1,
            "grasa": 0.5,
            "carbohidrato": 42.3,
        },
        {
            "platillo": "un vaso de jugo",
            "ingrediente": "jugo de naranja",
            "gramos": 250,
            "porcion": "estimada",
            "coincidencia": "Orange juice, raw",
            "fuente": "USDA SR Legacy #169098",
            "kcal": 112.5,
            "proteina": 1.8,
            "grasa": 0.5,
            "carbohidrato": 26.0,
        },
    ],
    "no_encontrados": [{"ingrediente": "chapulines", "gramos": 30, "motivo": "sin_coincidencia"}],
    "totales": {"calorias": 307.5, "masa": 400, "grasa": 1.0, "carbohidrato": 68.3, "proteina": 5.9},
    "avisos": ["Las calorías son una estimación aproximada a partir de la descripción."],
    "latencia_ms": 900,
}


class ServicioFalso:
    """Simula el servicio de IA: respuestas en orden por ruta y registro de lo que recibió."""

    def __init__(self, **por_ruta):
        self.por_ruta = {k: list(v) for k, v in por_ruta.items()}
        self.vistas: list[httpx.Request] = []

    def __call__(self, req: httpx.Request) -> httpx.Response:
        self.vistas.append(req)
        respuesta = self.por_ruta[req.url.path].pop(0)
        if isinstance(respuesta, Exception):
            raise respuesta
        return respuesta


@pytest.fixture
def servicio(settings, monkeypatch):
    settings.PANDA = {
        **settings.PANDA,
        "VISION": {**settings.PANDA["VISION"], "IA_SERVICE_URL": "http://ia:8000", "API_KEY": "clave-ia"},
    }
    falso = ServicioFalso()
    monkeypatch.setattr(ia_cliente, "cliente_compartido", lambda: httpx.Client(transport=httpx.MockTransport(falso)))
    return falso


def _responder(servicio, ruta, *respuestas):
    servicio.por_ruta[ruta] = list(respuestas)


# --- Comida por texto ----------------------------------------------------------------------------------------------
def test_texto_crea_la_comida_en_borrador_con_sus_fuentes(cliente, usuario, servicio):
    _responder(servicio, "/v1/texto/estimar", httpx.Response(200, json=RESPUESTA_TEXTO))
    r = cliente.post("/api/v1/comidas/texto", {"texto": "150 g de arroz y un vaso de jugo"}, format="json")
    assert r.status_code == 201, r.content
    d = r.json()
    assert d["comida"]["estado"] == "borrador" and d["comida"]["origen"] == "texto"
    arroz, jugo = d["comida"]["items"]
    assert arroz["kcal"] == 195 and arroz["fuenteKcal"] == "catalogo" and arroz["requiereRevision"] is False
    assert jugo["kcal"] == 113 and jugo["confianza"] == 0.6  # porción estimada: más rango
    assert jugo["kcalMax"] / jugo["kcal"] > arroz["kcalMax"] / arroz["kcal"]  # rango relativo más amplio
    assert d["comida"]["kcalTotal"] == 310  # totalizar redondea a decenas
    assert d["fuentes"][1]["fuente"] == "USDA SR Legacy #169098"
    assert d["noEncontrados"][0]["ingrediente"] == "chapulines"

    comida = Comida.objects.get(usuario=usuario)
    assert comida.origen == OrigenComida.TEXTO and comida.estimacion_original["modelo"].startswith("qwen3")
    assert servicio.vistas[0].headers["X-API-Key"] == "clave-ia"
    assert json.loads(servicio.vistas[0].content) == {"texto": "150 g de arroz y un vaso de jugo"}


def test_texto_reintenta_una_vez_lo_transitorio(cliente, servicio):
    _responder(servicio, "/v1/texto/estimar", httpx.ConnectError("sin red"), httpx.Response(200, json=RESPUESTA_TEXTO))
    assert cliente.post("/api/v1/comidas/texto", {"texto": "150 g de arroz"}, format="json").status_code == 201
    assert len(servicio.vistas) == 2


def test_texto_dos_fallos_transitorios_dan_503(cliente, servicio):
    _responder(servicio, "/v1/texto/estimar", httpx.Response(503), httpx.Response(429))
    r = cliente.post("/api/v1/comidas/texto", {"texto": "150 g de arroz"}, format="json")
    assert r.status_code == 503 and r.json()["error"]["code"] == "AI_UNAVAILABLE"
    assert Comida.objects.count() == 0


@pytest.mark.parametrize("codigo", ["TEXT_NOT_UNDERSTOOD", "FOOD_NOT_FOUND"])
def test_texto_reenvia_los_422_para_el_usuario(cliente, servicio, codigo):
    error = {"error": {"code": codigo, "message": "Mensaje para la persona.", "details": []}}
    _responder(servicio, "/v1/texto/estimar", httpx.Response(422, json=error))
    r = cliente.post("/api/v1/comidas/texto", {"texto": "hola qué tal"}, format="json")
    assert r.status_code == 422 and r.json()["error"]["code"] == codigo
    assert r.json()["error"]["message"] == "Mensaje para la persona." and len(servicio.vistas) == 1


@pytest.mark.parametrize(
    "respuesta",
    [httpx.Response(401, json={"error": {"code": "UNAUTHORIZED"}}), httpx.Response(200, text="no-json")],
)
def test_texto_errores_permanentes_no_se_reintentan(cliente, servicio, respuesta):
    _responder(servicio, "/v1/texto/estimar", respuesta)
    r = cliente.post("/api/v1/comidas/texto", {"texto": "150 g de arroz"}, format="json")
    assert r.status_code == 502 and r.json()["error"]["code"] == "AI_BAD_RESPONSE" and len(servicio.vistas) == 1


def test_texto_exige_perfil_y_avisos(api, crear_usuario, servicio):
    api.force_authenticate(crear_usuario(email="sin@perfil.mx", completo=False))
    r = api.post("/api/v1/comidas/texto", {"texto": "150 g de arroz"}, format="json")
    assert r.status_code == 409 and servicio.vistas == []


def test_texto_valida_y_requiere_sesion(cliente, servicio):
    from rest_framework.test import APIClient

    assert cliente.post("/api/v1/comidas/texto", {"texto": "a"}, format="json").status_code == 400
    assert APIClient().post("/api/v1/comidas/texto", {"texto": "150 g de arroz"}, format="json").status_code == 401
    assert servicio.vistas == []


# --- Actividad -----------------------------------------------------------------------------------------------------
def test_catalogo_usa_la_edad_del_perfil(cliente, servicio):
    _responder(
        servicio, "/v1/actividad/catalogo", httpx.Response(200, json={"compendio": "Adultos", "actividades": []})
    )
    r = cliente.get("/api/v1/actividad/catalogo?categoria=Caminar")
    assert r.status_code == 200 and r.json()["compendio"] == "Adultos"
    assert dict(servicio.vistas[0].url.params) == {"edad": "29", "categoria": "Caminar"}


def test_calculo_usa_peso_y_edad_del_perfil(cliente, servicio):
    _responder(servicio, "/v1/actividad/calcular", httpx.Response(200, json={"minutos": 51, "tiempo": "51 min"}))
    r = cliente.post("/api/v1/actividad/calcular", {"kcal": 500, "codigo": "1719060"}, format="json")
    assert r.status_code == 200 and r.json()["minutos"] == 51
    enviado = json.loads(servicio.vistas[0].content)
    assert enviado == {"kcal": 500.0, "codigo": "1719060", "neto": True, "peso_kg": 70.0, "edad": 29}


def test_codigo_de_actividad_inexistente_da_404(cliente, servicio):
    error = {"error": {"code": "NOT_FOUND", "message": "No existe una actividad con ese código.", "details": []}}
    _responder(servicio, "/v1/actividad/calcular", httpx.Response(404, json=error))
    r = cliente.post("/api/v1/actividad/calcular", {"kcal": 500, "codigo": "000"}, format="json")
    assert r.status_code == 404


def test_actividad_sin_perfil_da_409(api, crear_usuario, servicio):
    api.force_authenticate(crear_usuario(email="sin@perfil.mx", completo=False))
    assert api.get("/api/v1/actividad/catalogo").status_code == 409


# --- Asistente -----------------------------------------------------------------------------------------------------
def test_asistente_manda_solo_el_contexto_de_quien_pregunta(cliente, usuario, crear_usuario, servicio):
    otro = crear_usuario(email="otra@persona.mx")
    ahora = timezone.now()
    Comida.objects.create(usuario=usuario, origen="manual", kcal_total=400, kcal_min=350, kcal_max=450)
    Comida.objects.create(usuario=otro, origen="manual", kcal_total=999, kcal_min=900, kcal_max=1100)
    Comida.objects.create(
        usuario=usuario,
        origen="manual",
        consumida_at=ahora - timedelta(days=3),
        kcal_total=777,
        kcal_min=0,
        kcal_max=800,
    )
    _responder(servicio, "/v1/asistente/responder", httpx.Response(200, json={"respuesta": "Hola", "en_tema": True}))
    r = cliente.post("/api/v1/asistente", {"mensaje": "¿Cuánto llevo hoy?"}, format="json")
    assert r.status_code == 200 and r.json() == {"respuesta": "Hola", "enTema": True}
    enviado = json.loads(servicio.vistas[0].content)
    assert enviado["contexto"]["perfil"]["peso_kg"] == 70.0 and enviado["mensaje"] == "¿Cuánto llevo hoy?"
    assert [c["kcal"] for c in enviado["contexto"]["comidas_hoy"]] == [
        400
    ]  # ni la de otra persona ni la de hace 3 días


def test_asistente_valida_el_mensaje(cliente, servicio):
    assert cliente.post("/api/v1/asistente", {"mensaje": ""}, format="json").status_code == 400
    largo = {"mensaje": "hola", "historial": [{"rol": "usuario", "texto": "x"}] * 11}
    assert cliente.post("/api/v1/asistente", largo, format="json").status_code == 400


def test_cliente_sin_configuracion(settings):
    from django.core.exceptions import ImproperlyConfigured

    settings.PANDA = {**settings.PANDA, "VISION": {**settings.PANDA["VISION"], "IA_SERVICE_URL": "", "API_KEY": ""}}
    with pytest.raises(ImproperlyConfigured):
        ia_cliente.ClienteIA()


def test_decimal_de_perfil_se_envia_como_numero(cliente, usuario, servicio):
    usuario.perfil.peso_kg = Decimal("70.55")
    usuario.perfil.save()
    _responder(servicio, "/v1/actividad/calcular", httpx.Response(200, json={"minutos": 1}))
    cliente.post("/api/v1/actividad/calcular", {"kcal": 100, "codigo": "1"}, format="json")
    assert json.loads(servicio.vistas[0].content)["peso_kg"] == 70.55


# --- Fase 4 · HU-91 ------------------------------------------------------------------------------------------------
def test_texto_no_reintenta_un_timeout(cliente, servicio):
    _responder(servicio, "/v1/texto/estimar", httpx.ReadTimeout("lento"), httpx.Response(200, json=RESPUESTA_TEXTO))
    r = cliente.post("/api/v1/comidas/texto", {"texto": "150 g de arroz"}, format="json")
    assert r.status_code == 503 and r.json()["error"]["code"] == "AI_UNAVAILABLE"
    assert len(servicio.vistas) == 1  # el LLM ya consumió el presupuesto: no se repite


def test_actividad_si_reintenta_un_timeout(cliente, servicio):
    catalogo = {"compendio": "Adultos 2024", "factor_o2": 3.5, "actividades": []}
    _responder(servicio, "/v1/actividad/catalogo", httpx.ReadTimeout("lento"), httpx.Response(200, json=catalogo))
    assert cliente.get("/api/v1/actividad/catalogo").status_code == 200
    assert len(servicio.vistas) == 2


def test_texto_de_mas_de_5000_kcal_responde_422_sin_guardar(cliente, servicio):
    enorme = {
        **RESPUESTA_TEXTO,
        "alimentos": [{**RESPUESTA_TEXTO["alimentos"][0], "gramos": 2000, "kcal": 2600.0} for _ in range(3)],
    }
    _responder(servicio, "/v1/texto/estimar", httpx.Response(200, json=enorme))
    r = cliente.post("/api/v1/comidas/texto", {"texto": "6 kg de arroz"}, format="json")
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"
    assert r.json()["error"]["details"][0]["field"] == "texto"
    assert Comida.objects.count() == 0
