"""La regla de referencia: zona, y si no hay datos suficientes, ciudad, tipo y todo."""
import numpy as np
import pandas as pd

from precio_vivienda.zonas import PrecioPorZona


def ventas():
    filas = [{"lat": 4.651, "lon": -74.051, "l3": "Bogotá", "property_type": "Casa", "surface_total": 100.0}] * 5    # una zona: 5 M/m²
    filas += [{"lat": 4.7 + i / 100, "lon": -74.1, "l3": "Bogotá", "property_type": "Casa", "surface_total": 100.0} for i in range(10)]
    filas += [{"lat": 6.2, "lon": -75.5, "l3": "Medellín", "property_type": "Oficina", "surface_total": 100.0}] * 3
    X = pd.DataFrame(filas)
    y = [500e6] * 5 + [300e6] * 10 + [800e6] * 3
    return X, y


def test_usa_la_zona_y_si_no_baja_de_nivel():
    z = PrecioPorZona.desde_ventas(*ventas())
    assert z.consultar(4.652, -74.052, "Bogotá", "Casa") == (5e6, "zona", 5)
    m, nivel, n = z.consultar(4.9, -74.2, "Bogotá", "Casa")            # sin zona con 5 ventas: la ciudad (15 casas)
    assert nivel == "ciudad" and n == 15 and m == 3e6
    assert z.consultar(6.0, -75.0, "Medellín", "Oficina")[1] == "tipo"   # solo 3 oficinas en la ciudad: el tipo
    assert z.consultar(6.0, -75.0, "Cali", "Local comercial")[1] == "todo"


def test_guardar_y_cargar_da_lo_mismo(tmp_path):
    X, y = ventas()
    z = PrecioPorZona.desde_ventas(X, y)
    z.guardar(tmp_path / "z.json")
    assert np.allclose(PrecioPorZona.cargar(tmp_path / "z.json").estimar(X), z.estimar(X))
