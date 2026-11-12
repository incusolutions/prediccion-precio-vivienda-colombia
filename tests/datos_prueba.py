"""Ventas inventadas con la forma de los datos reales (para probar sin los 540 MB)."""
import numpy as np
import pandas as pd

CIUDADES = {"Bogotá D.C": (4.65, -74.07, 4_500_000), "Medellín": (6.24, -75.58, 4_000_000), "Cali": (3.43, -76.52, 3_000_000)}
TIPOS = ["Apartamento", "Casa", "Oficina", "Local comercial"]


def ventas(n=600, semilla=0):
    azar = np.random.default_rng(semilla)
    filas = []
    for _ in range(n):
        ciudad = azar.choice(list(CIUDADES))
        lat, lon, m2_ciudad = CIUDADES[ciudad]
        lat, lon = lat + azar.normal(0, 0.03), lon + azar.normal(0, 0.03)
        area = float(azar.uniform(30, 300))
        banos = float(max(1, round(area / 60)))
        zona = 1 + 8 * (lat - CIUDADES[ciudad][0])                     # más al norte, más caro (como en Bogotá)
        precio = area * m2_ciudad * zona * azar.lognormal(0, 0.15)
        filas.append({"property_type": azar.choice(TIPOS), "l3": ciudad, "l4": None, "lat": lat, "lon": lon,
                      "surface_total": area, "rooms": np.nan, "bedrooms": np.nan, "bathrooms": banos, "price": precio})
    return pd.DataFrame(filas)
