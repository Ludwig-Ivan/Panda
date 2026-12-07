# tests/test_filtro_comida.py
"""Filtro «¿es comida?» (app/vision/filtro.py). Se prueba con un filtro fijo: la CI no descarga SigLIP2."""

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.vision.filtro import COMIDA, NO_COMIDA, FiltroFijo, FiltroSiglip, sumar_comida

from .conftest import CLAVE, esperar_listo, imagen_bytes


def _cliente(settings, prob):
    c = TestClient(create_app(settings))
    c.__enter__()
    esperar_listo(c)
    c.app.state.estado.componentes["filtro"] = FiltroFijo(prob)
    return c


def _estimar(c):
    return c.post(
        "/v1/vision/estimar", headers={"X-API-Key": CLAVE}, files={"foto": ("p.jpg", imagen_bytes(), "image/jpeg")}
    )


def test_rechaza_lo_que_no_es_comida(settings):
    c = _cliente(settings, 0.12)
    try:
        r = _estimar(c)
    finally:
        c.__exit__(None, None, None)
    assert r.status_code == 422
    error = r.json()["error"]
    assert error["code"] == "NO_FOOD_DETECTED"
    assert error["details"][0]["probabilidad_comida"] == 0.12


def test_deja_pasar_la_comida(settings):
    c = _cliente(settings, 0.93)
    try:
        r = _estimar(c)
    finally:
        c.__exit__(None, None, None)
    assert r.status_code == 200 and r.json()["nutrientes"]["calorias"]["valor"] > 0


def test_el_umbral_se_configura(tmp_path):
    s = Settings(api_keys=[CLAVE], modelo="falso", modelo_dir=tmp_path, filtro_comida="no", filtro_comida_umbral=0.9)
    c = _cliente(s, 0.8)
    try:
        assert _estimar(c).status_code == 422
    finally:
        c.__exit__(None, None, None)


def test_apagado_por_defecto_no_filtra(cliente, auth):
    assert Settings(_env_file=None).filtro_comida == "no"  # sin leer el .env local
    assert "filtro" not in cliente.app.state.estado.resumen()
    r = cliente.post("/v1/vision/estimar", headers=auth, files={"foto": ("p.jpg", imagen_bytes(), "image/jpeg")})
    assert r.status_code == 200


def test_encendido_sin_filtro_cargado_responde_503(tmp_path, monkeypatch):
    import app.main as main

    def sin_red(_settings):
        def _cargar():
            raise RuntimeError("sin red")  # la CI no descarga SigLIP2

        return _cargar

    monkeypatch.setattr(main, "_fabrica_filtro", sin_red)
    s = Settings(api_keys=[CLAVE], modelo="falso", modelo_dir=tmp_path, filtro_comida="siglip")
    app = create_app(s, cargar=False)
    with TestClient(app) as c:
        main.cargar_componentes(app.state.estado, s, en_segundo_plano=False)
        assert app.state.estado.resumen()["filtro"] == "error"
        assert c.get("/ready").status_code == 503
        assert _estimar(c).status_code == 503


def test_suma_solo_las_frases_de_comida():
    probs = [0.1] * len(COMIDA) + [0.0] * len(NO_COMIDA)
    assert sumar_comida(probs, len(COMIDA)) == pytest.approx(0.1 * len(COMIDA))
    assert sumar_comida([0.0] * len(COMIDA) + [1.0], len(COMIDA)) == 0.0


def test_filtro_siglip_con_un_modelo_diminuto():
    """Misma cuenta que SiglipModel.logits_per_image, con un SigLIP aleatorio y un procesador simulado."""
    torch = pytest.importorskip("torch")
    from transformers import SiglipConfig, SiglipModel

    cfg = SiglipConfig(
        text_config=dict(
            hidden_size=32,
            intermediate_size=64,
            num_hidden_layers=1,
            num_attention_heads=2,
            vocab_size=100,
            max_position_embeddings=64,
            bos_token_id=None,
            eos_token_id=None,
        ),
        vision_config=dict(
            hidden_size=32,
            intermediate_size=64,
            num_hidden_layers=1,
            num_attention_heads=2,
            image_size=224,
            patch_size=32,
        ),
    )
    modelo = SiglipModel(cfg).eval()
    ids = torch.randint(0, 100, (4, 64))
    pixeles = torch.randn(1, 3, 224, 224)

    class Procesador:
        def __call__(self, text=None, images=None, **_):
            return {"input_ids": ids} if text is not None else {"pixel_values": pixeles}

    f = FiltroSiglip(modelo, Procesador(), torch.device("cpu"), ["a", "b", "c", "d"], n_comida=2)
    esperado = modelo(input_ids=ids, pixel_values=pixeles).logits_per_image.softmax(-1)[0, :2].sum().item()
    assert f.probabilidad_comida(None) == pytest.approx(esperado, abs=1e-5)
