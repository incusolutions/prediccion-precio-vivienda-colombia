"""Cada filtro de la limpieza hace lo que dice, con anuncios inventados (no necesita los datos reales)."""
import numpy as np
import pandas as pd

from precio_vivienda import config as C
from precio_vivienda.limpieza import limpiar

BUENO = {"operation_type": "Venta", "currency": "COP", "property_type": "Apartamento", "price": 300_000_000,
         "surface_total": 80.0, "lat": 4.65, "lon": -74.05, "l3": "Bogotá D.C", "l4": "Chapinero",
         "rooms": 3.0, "bedrooms": 2.0, "bathrooms": 2.0, "start_date": "2019-10-15"}


def anuncios(*cambios):
    """Un anuncio válido por cada diccionario de cambios (cada uno con un precio distinto para no ser repetido)."""
    return pd.DataFrame([{**BUENO, "price": BUENO["price"] + i, **c} for i, c in enumerate(cambios)])


def test_un_anuncio_valido_pasa_con_las_columnas_esperadas():
    limpios, embudo = limpiar(anuncios({}))
    assert len(limpios) == 1 and list(limpios.columns) == C.COLUMNAS_LIMPIAS
    assert [n for _, n in embudo] == [1, 1, 1, 1, 1]


def test_quita_arriendos_otras_monedas_faltantes_y_tipos_que_no_son_vivienda():
    limpios, _ = limpiar(anuncios({}, {"operation_type": "Arriendo"}, {"currency": "USD"}, {"price": np.nan},
                                  {"surface_total": np.nan}, {"l3": np.nan}, {"property_type": "Lote"},
                                  {"property_type": "Otro"}, {"property_type": "Casa"}))
    assert sorted(limpios["property_type"]) == ["Apartamento", "Casa"]


def test_quita_areas_y_precios_absurdos_y_conserva_los_bordes():
    limpios, _ = limpiar(anuncios({"surface_total": 14}, {"surface_total": 15}, {"surface_total": 1_000}, {"surface_total": 1_001},
                                  {"surface_total": -36}, {"price": 19_999_999}, {"price": 20_000_000},
                                  {"price": 10_000_000_000}, {"price": 10_000_000_001}))
    assert sorted(limpios["surface_total"]) == [15, 80, 80, 1_000]
    assert sorted(limpios["price"].astype("int64")) == [20_000_000, 300_000_001, 300_000_002, 10_000_000_000]


def test_quita_repetidos_pero_no_confunde_los_anuncios_sin_coordenadas():
    df = pd.DataFrame([BUENO, BUENO, {**BUENO, "lat": np.nan, "lon": np.nan}, {**BUENO, "lat": np.nan, "lon": np.nan}])
    limpios, embudo = limpiar(df)
    assert dict(embudo)["Sin anuncios repetidos"] == 3          # los dos sin coordenadas no cuentan como repetidos entre sí
    assert len(limpios) == 1 and dict(embudo)["Con coordenadas"] == 1


def test_el_embudo_va_de_mas_a_menos():
    _, embudo = limpiar(anuncios({}, {"currency": "USD"}, {"surface_total": 5}, {"lat": np.nan}))
    filas = [n for _, n in embudo]
    assert filas == sorted(filas, reverse=True) and filas[0] == 4 and filas[-1] == 1
