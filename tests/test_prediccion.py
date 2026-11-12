"""El estimador que usará la API: revisa la entrada y devuelve estimado y rango."""
import json

import joblib
import pytest
from sklearn.model_selection import cross_val_predict

from datos_prueba import ventas
from precio_vivienda.evaluacion import pliegues, rango_desde_validacion, separar
from precio_vivienda.modelo import construir
from precio_vivienda.prediccion import Estimador, validar

CASA = {"property_type": "Apartamento", "l3": "Bogotá D.C", "lat": 4.68, "lon": -74.05, "surface_total": 80, "bathrooms": 2}


@pytest.fixture(scope="module")
def estimador(tmp_path_factory):
    carpeta = tmp_path_factory.mktemp("modelo")
    X_ent, _, y_ent, _ = separar(ventas(600))
    rango = rango_desde_validacion(cross_val_predict(construir(arboles=20), X_ent, y_ent, cv=pliegues()), y_ent)
    joblib.dump(construir(arboles=20).fit(X_ent, y_ent), carpeta / "modelo.joblib")
    (carpeta / "rango.json").write_text(json.dumps(rango), encoding="utf-8")
    (carpeta / "ficha.json").write_text(json.dumps({"prueba": {}}), encoding="utf-8")
    return Estimador(carpeta)


def test_estima_con_rango(estimador):
    r = estimador.estimar(CASA)[0]
    assert 0 < r["bajo"] < r["estimado"] < r["alto"]


def test_varias_a_la_vez_y_banos_opcionales(estimador):
    sin_banos = {k: v for k, v in CASA.items() if k != "bathrooms"}
    assert len(estimador.estimar([CASA, sin_banos, {**CASA, "surface_total": 200}])) == 3


def test_mas_area_vale_mas_en_el_mismo_lugar(estimador):
    chico, grande = estimador.estimar([{**CASA, "surface_total": 50}, {**CASA, "surface_total": 250}])
    assert grande["estimado"] > chico["estimado"]


@pytest.mark.parametrize("cambio, mensaje", [
    ({"property_type": "Lote"}, "Tipo de inmueble"),
    ({"surface_total": 5}, "área"),
    ({"surface_total": 5_000}, "área"),
    ({"lat": 40.7, "lon": -74.0}, "fuera de Colombia"),
    ({"bathrooms": 50}, "baños"),
    ({"l3": None}, "Falta: l3"),
])
def test_rechaza_entradas_que_el_modelo_no_conoce(estimador, cambio, mensaje):
    assert any(mensaje in e for e in validar({**CASA, **cambio}))
    with pytest.raises(ValueError, match=mensaje):
        estimador.estimar({**CASA, **cambio})


def test_una_entrada_correcta_no_tiene_errores():
    assert validar(CASA) == []
