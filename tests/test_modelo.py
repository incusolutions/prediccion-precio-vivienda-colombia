"""Variables derivadas y pipeline: sin fuga de datos, y el modelo aprende algo con datos inventados."""
import numpy as np
import pandas as pd
import pytest
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor

from datos_prueba import ventas
from precio_vivienda.evaluacion import separar
from precio_vivienda.modelo import ENTRADAS, construir, construir_final
from precio_vivienda.variables import agregar


def test_las_variables_derivadas_no_usan_el_precio():
    d = ventas(20)
    con_precio = agregar(d)
    sin_precio = agregar(d.drop(columns="price"))
    otro_precio = agregar(d.assign(price=1.0))
    nuevas = ["lat_mas_lon", "lat_menos_lon", "m2_por_bano", "log_m2"]
    pd.testing.assert_frame_equal(con_precio[nuevas], sin_precio[nuevas])
    pd.testing.assert_frame_equal(con_precio[nuevas], otro_precio[nuevas])


def test_variables_derivadas_valores_y_casos_borde():
    x = agregar(pd.DataFrame({"lat": [4.0, 4.0, 4.0], "lon": [-74.0, -74.0, -74.0], "surface_total": [100.0, 100.0, 100.0],
                              "bathrooms": [2.0, 0.0, np.nan]}))
    assert x["lat_mas_lon"].tolist() == [-70.0] * 3 and x["lat_menos_lon"].tolist() == [78.0] * 3
    assert x.loc[0, "m2_por_bano"] == 50 and x.loc[1, "m2_por_bano"] == 100        # 0 baños se toma como 1: sin división por cero
    assert np.isnan(x.loc[2, "m2_por_bano"])                                        # faltante: lo imputa el pipeline
    assert np.isclose(x.loc[0, "log_m2"], np.log1p(100))


@pytest.fixture(scope="module")
def entrenado():
    X_ent, X_prueba, y_ent, y_prueba = separar(ventas(800))
    return construir(arboles=30).fit(X_ent, y_ent), X_ent, X_prueba, y_ent, y_prueba


def test_el_modelo_le_gana_a_predecir_siempre_el_promedio(entrenado):
    modelo, _, X_prueba, y_ent, y_prueba = entrenado
    error_modelo = np.abs(modelo.predict(X_prueba) - y_prueba).mean()
    error_promedio = np.abs(np.mean(y_ent) - y_prueba).mean()
    assert error_modelo < 0.6 * error_promedio


def test_predice_con_ciudad_desconocida_y_sin_banos(entrenado):
    modelo, X_ent, *_ = entrenado
    nueva = X_ent.iloc[[0]].copy()
    nueva["l3"], nueva["bathrooms"] = "Ciudad Que No Existe", np.nan
    pred = modelo.predict(nueva[ENTRADAS])
    assert np.isfinite(pred).all() and (pred > 0).all()                              # el precio nunca sale negativo (logaritmo)


def test_lo_que_aprende_la_preparacion_sale_solo_del_entrenamiento(entrenado):
    modelo, X_ent, *_ = entrenado
    mediana_aprendida = modelo.regressor_.named_steps["preparacion"].named_transformers_["num"][0].statistics_
    mediana_entrenamiento = agregar(X_ent)[["lat", "lon", "surface_total", "bathrooms"]].median().to_numpy()
    assert np.allclose(mediana_aprendida[:4], mediana_entrenamiento)


@pytest.mark.parametrize("regresor", [RandomForestRegressor(10, random_state=0), HistGradientBoostingRegressor(max_iter=20)])
def test_acepta_otro_regresor_para_los_experimentos(regresor):
    X_ent, X_prueba, y_ent, _ = separar(ventas(300))
    modelo = construir(regresor=regresor).fit(X_ent, y_ent)
    assert modelo.regressor_.named_steps["modelo"].__class__ is regresor.__class__
    assert (modelo.predict(X_prueba) > 0).all()


def test_el_modelo_final_es_coherente_con_los_banos_y_el_area():
    """El boosting con reglas nunca baja el precio al agregar baños o área; el promedio casi nunca baja más de 5 %."""
    X_ent, X_prueba, y_ent, _ = separar(ventas(800))
    final = construir_final().fit(X_ent, y_ent)
    reglas = final.named_estimators_["boosting_con_reglas"]
    base = X_prueba.assign(bathrooms=2.0)
    for m in (reglas, final):
        mas_banos = m.predict(base.assign(bathrooms=3.0)) / m.predict(base) - 1
        mas_area = m.predict(base.assign(surface_total=base["surface_total"] + 10)) / m.predict(base) - 1
        if m is reglas:                                              # con las reglas: nunca baja, ni un poco
            assert (mas_banos < -1e-9).mean() == 0 and (mas_area < -1e-9).mean() == 0
        else:                                                        # el promedio: casi nunca baja más de 5 %
            assert (mas_banos < -0.05).mean() <= 0.05 and (mas_area < -0.05).mean() <= 0.05
