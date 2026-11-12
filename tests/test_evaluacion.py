"""Reparto, reglas simples y rango de predicción."""
import numpy as np
import pandas as pd

from datos_prueba import ventas
from precio_vivienda.evaluacion import (aplicar_rango, banda, banos_comunes, importancia, maximo_banos, metricas, promedio_por_zona, rango_desde_validacion,
                                        separar)
from precio_vivienda.modelo import construir


def test_la_prueba_es_el_25_por_ciento_y_no_se_mezcla():
    d = ventas(400)
    X_ent, X_prueba, y_ent, y_prueba = separar(d)
    assert len(X_prueba) == 100 and not set(X_ent.index) & set(X_prueba.index)
    assert "price" not in X_ent.columns                                       # el objetivo no entra como variable


def test_metricas_en_un_caso_conocido():
    m = metricas([110, 90, 200], [100, 100, 100])
    assert m["mae"] == 40 and m["error_pct_mediano"] == 10 and m["dentro_10"] == 2 / 3


def test_promedio_por_zona_usa_la_zona_y_si_no_hay_la_ciudad():
    ent = pd.DataFrame({"lat": [4.651] * 5 + [6.0] * 10, "lon": [-74.051] * 5 + [-75.0] * 10, "l3": ["Bogotá"] * 5 + ["Medellín"] * 10,
                        "property_type": ["Casa"] * 15, "surface_total": [100.0] * 15})
    y = [500e6] * 5 + [300e6] * 10                                           # zona de Bogotá: 5 M/m²; Medellín: 3 M/m²
    nuevas = pd.DataFrame({"lat": [4.652, 6.5], "lon": [-74.052, -75.5], "l3": ["Bogotá", "Medellín"],
                           "property_type": ["Casa", "Casa"], "surface_total": [50.0, 50.0]})
    assert np.allclose(promedio_por_zona(ent, y, nuevas), [250e6, 150e6])   # la 2.ª no tiene zona con ventas: usa la ciudad


def test_rango_cubre_cerca_del_90_y_queda_alrededor_de_la_estimacion():
    azar = np.random.default_rng(0)
    pred = azar.uniform(50e6, 3_000e6, 5_000)
    real = pred * azar.lognormal(0, 0.25, 5_000)
    rango = rango_desde_validacion(pred, real)
    bajo, alto = aplicar_rango(pred, rango)
    assert (bajo < pred).all() and (pred < alto).all()
    assert 0.88 < ((real >= bajo) & (real <= alto)).mean() < 0.92
    assert [b["banda"] for b in rango["bandas"]] == list(dict.fromkeys(banda(np.sort(pred))))


def test_importancia_desordena_cada_dato_y_lo_ordena_de_mas_a_menos():
    X_ent, X_prueba, y_ent, y_prueba = separar(ventas(600))
    pesos = importancia(construir(arboles=20).fit(X_ent, y_ent), X_prueba, y_prueba, repeticiones=2)
    aumentos = [p["aumento_error_medio"] for p in pesos]
    assert aumentos == sorted(aumentos, reverse=True) and pesos[0]["variable"] == "Área"
    assert next(p for p in pesos if p["variable"] == "Ubicación exacta")["columnas"] == ["lat", "lon"]   # juntas


def test_banos_comunes_segun_el_area():
    filas = [{"property_type": "Apartamento", "surface_total": 50.0, "bathrooms": b} for b in [1] * 40 + [2] * 60 + [3] * 1]
    filas += [{"property_type": "Apartamento", "surface_total": 90.0, "bathrooms": b} for b in [2] * 50 + [3] * 30]
    tabla = banos_comunes(pd.DataFrame(filas))
    assert maximo_banos(tabla, "Apartamento", 53) == 2           # 3 baños: 1 de 101 ventas, no es común
    assert maximo_banos(tabla, "Apartamento", 95) == 3
    assert maximo_banos(tabla, "Casa", 95) is None                # tipo sin datos: no se sabe
