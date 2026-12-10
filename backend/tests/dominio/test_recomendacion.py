# tests/dominio/test_recomendacion.py
from hypothesis import given
from hypothesis import strategies as st

from panda.dominio.recomendacion import (
    ActividadCatalogo,
    Intensidad,
    NivelActividad,
    ParametrosRecomendacion,
    factor_k,
    kcal_por_minuto,
    met_para,
    planificar,
    recomendar,
)

CAMINAR = ActividadCatalogo(1, "Caminar a paso moderado", 3.5, Intensidad.MODERADA)
BICI = ActividadCatalogo(4, "Bicicleta recreativa", 6.8, Intensidad.VIGOROSA)
TROTAR = ActividadCatalogo(5, "Trotar", 7.0, Intensidad.VIGOROSA)
YOGA = ActividadCatalogo(6, "Yoga", 2.5, Intensidad.LIGERA)
CATALOGO = [CAMINAR, BICI, TROTAR, YOGA]


def test_formula_met_neto():
    assert round(kcal_por_minuto(6.8, 70), 3) == 7.105


def test_ejemplo_450_kcal_70_kg_moderado():
    r = recomendar(450, 70, NivelActividad.MODERADO, CATALOGO, preferidas=set())
    resumen = {a.actividad.nombre: (a.duracion_min, a.sesiones, a.kcal_estimadas) for a in r.actividades}
    assert resumen["Bicicleta recreativa"] == (65, 1, 462)
    assert resumen["Trotar"] == (65, 1, 478)
    assert resumen["Caminar a paso moderado"] == (160, 4, 490)
    assert r.formula_version == "met-neto-v2"


def test_sedentario_no_recibe_vigorosas():
    r = recomendar(450, 70, NivelActividad.SEDENTARIO, CATALOGO, set())
    assert all(a.actividad.intensidad != Intensidad.VIGOROSA for a in r.actividades)


def test_preferidas_van_primero():
    r = recomendar(300, 70, NivelActividad.ALTO, CATALOGO, preferidas={5})
    assert r.actividades[0].actividad.id == 5 and r.actividades[0].es_preferida


def test_descarta_si_supera_180_min():
    assert planificar(2000, 2.0, ParametrosRecomendacion()) is None


def test_cero_kcal_devuelve_lista_vacia_con_mensaje():
    r = recomendar(0, 70, NivelActividad.MODERADO, CATALOGO, set())
    assert r.actividades == () and r.mensaje


@given(kcal=st.integers(1, 5000), peso=st.floats(30, 300), nivel=st.sampled_from(list(NivelActividad)))
def test_limites_de_seguridad(kcal, peso, nivel):
    r = recomendar(kcal, peso, nivel, CATALOGO, set())
    for a in r.actividades:
        assert a.duracion_min % 5 == 0 and 5 <= a.duracion_min <= 180
        assert 1 <= a.sesiones <= 4
        assert a.duracion_min // a.sesiones <= 90
        assert a.kcal_estimadas >= kcal - 1  # la duración se redondea hacia arriba


# --- v2: K según la edad y MET de adultos mayores (PF-05 del reporte final de pruebas) ---

CAMINAR_2024 = ActividadCatalogo(7, "Caminar a paso moderado", 3.8, Intensidad.MODERADA, met_60=5.3)


def test_k_cambia_a_los_60_anios():
    assert factor_k(None) == 3.5
    assert factor_k(59) == 3.5
    assert factor_k(60) == 2.7
    assert factor_k(85) == 2.7


def test_met_de_adultos_mayores_solo_desde_los_60():
    assert met_para(CAMINAR_2024, 30) == 3.8
    assert met_para(CAMINAR_2024, None) == 3.8
    assert met_para(CAMINAR_2024, 65) == 5.3
    assert met_para(CAMINAR, 65) == 3.5  # sin met_60 se usa el de adultos


def test_igual_que_ia_service_65_anios_70_kg_500_kcal_caminando():
    # ia-service: (5.3 − 1) × 2.7 × 70 / 200 = 4.0635 kcal/min → 500 / 4.0635 = 123 min
    kpm = kcal_por_minuto(met_para(CAMINAR_2024, 65), 70, 65)
    assert round(kpm, 4) == 4.0635
    assert round(500 / kpm) == 123
    r = recomendar(500, 70, NivelActividad.MODERADO, [CAMINAR_2024], set(), edad=65)
    a = r.actividades[0]
    # El backend redondea hacia arriba a múltiplos de 5 y reparte en sesiones de 45 min como máximo
    assert (a.duracion_min, a.sesiones) == (135, 3)
    assert r.edad == 65


def test_menor_de_60_usa_k_de_adultos():
    kpm = kcal_por_minuto(met_para(CAMINAR_2024, 30), 70, 30)
    assert round(kpm, 4) == round((3.8 - 1) * 3.5 * 70 / 200, 4)
