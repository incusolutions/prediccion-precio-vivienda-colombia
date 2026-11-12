"""Variables derivadas de las entradas (ninguna usa el precio: no hay fuga de datos)."""
import numpy as np


def agregar(X):
    X = X.copy()
    X["lat_mas_lon"] = X["lat"] + X["lon"]                         # coordenadas rotadas 45°: los árboles cortan en diagonal
    X["lat_menos_lon"] = X["lat"] - X["lon"]
    X["m2_por_bano"] = X["surface_total"] / X["bathrooms"].clip(lower=1)
    X["log_m2"] = np.log1p(X["surface_total"])
    return X
