import pytest
from django.core.management import call_command

from panda.catalogos.models import Actividad, Alimento

pytestmark = pytest.mark.django_db
CABECERA = "nombre,alias,kcal_100g,porcion_tipica_g,fuente_ref\n"


def test_carga_idempotente_y_el_curado_gana(tmp_path):
    (tmp_path / "alimentos_fdc.csv").write_text(CABECERA + "Arroz rojo,,130,100,1\n", encoding="utf-8")
    (tmp_path / "alimentos_curados.csv").write_text(
        CABECERA + "Arroz rojo,arroz,150,120,curado-004\n", encoding="utf-8"
    )
    (tmp_path / "actividades_met.csv").write_text(
        "codigo_compendium,nombre,met,intensidad\n12020,Trotar,7.0,vigorosa\n", encoding="utf-8"
    )
    call_command("cargar_catalogos", dir=str(tmp_path))
    call_command("cargar_catalogos", dir=str(tmp_path))  # la segunda vez no duplica
    arroz = Alimento.objects.get()
    assert (arroz.fuente, float(arroz.kcal_100g), arroz.alias) == ("curado", 150.0, ["arroz"])
    assert Actividad.objects.count() == 1


@pytest.mark.xfail(
    strict=True,
    reason=("T-138: Se pospone intencionalmente completar el catálogo hasta alcanzar el mínimo de 50 alimentos."),
)
def test_los_csv_del_repositorio_cumplen_las_restricciones():
    call_command("cargar_catalogos")  # falla con IntegrityError si un MET no cuadra con su intensidad
    assert Alimento.objects.count() >= 50, "T-138: el catálogo debe tener al menos 50 alimentos"
    assert Actividad.objects.filter(intensidad="ligera").exists()


def test_carga_met_60_y_desactiva_las_que_ya_no_estan(tmp_path):
    (tmp_path / "alimentos_fdc.csv").write_text(CABECERA, encoding="utf-8")
    (tmp_path / "alimentos_curados.csv").write_text(CABECERA, encoding="utf-8")
    vieja = "codigo_compendium,nombre,met,intensidad\n12020,Trotar,7.0,vigorosa\n"
    (tmp_path / "actividades_met.csv").write_text(vieja, encoding="utf-8")
    call_command("cargar_catalogos", dir=str(tmp_path))
    nueva = "codigo_compendium,nombre,met,met_60,intensidad\n1719060,Caminar a paso moderado,3.8,5.3,moderada\n"
    (tmp_path / "actividades_met.csv").write_text(nueva, encoding="utf-8")
    call_command("cargar_catalogos", dir=str(tmp_path))
    caminar = Actividad.objects.get(codigo_compendium="1719060")
    assert (float(caminar.met), float(caminar.met_60), caminar.activo) == (3.8, 5.3, True)
    assert Actividad.objects.get(codigo_compendium="12020").activo is False


def test_el_csv_de_actividades_del_repositorio_es_valido():
    from django.conf import settings

    call_command("cargar_catalogos", dir=str(settings.BASE_DIR / "data"))
    activas = Actividad.objects.filter(activo=True)
    assert activas.count() == 95
    assert not activas.filter(met_60__isnull=True).exists()
