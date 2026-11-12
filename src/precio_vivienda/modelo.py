"""El modelo: variables derivadas → imputar, escalar y codificar → bosque aleatorio, aprendiendo el LOGARITMO del precio.

Todo va en un solo Pipeline: lo que se aprende al preparar los datos (medianas, categorías) sale solo del entrenamiento,
y al predecir se aplica exactamente lo mismo.
"""
import numpy as np
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor, VotingRegressor
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

from . import config as C
from .variables import agregar
from .zonas import ReferenciaZona

# Lo que se le pide a quien usa la app (y el orden en que el modelo las recibe).
ENTRADAS = ["property_type", "l3", "lat", "lon", "surface_total", "bathrooms"]
NUMERICAS = ["lat", "lon", "surface_total", "bathrooms", "lat_mas_lon", "lat_menos_lon", "m2_por_bano", "log_m2"]
CATEGORICAS = ["property_type", "l3"]


def construir(arboles=C.ARBOLES, hoja=C.HOJA, semilla=C.SEMILLA, n_jobs=None, regresor=None, con_referencia=False, sin=()):
    """El pipeline completo. `regresor`: otro modelo de scikit-learn en vez del bosque (para los experimentos).
    `con_referencia`: agrega el precio por m² de referencia de la zona y el tipo como variable (ver zonas.ReferenciaZona).
    `sin`: variables numéricas que NO entran al modelo (p. ej. ["m2_por_bano"]).
    Las columnas salen con nombre («num__bathrooms»…), así un boosting puede recibir reglas de monotonía por nombre."""
    numericas = [c for c in NUMERICAS if c not in sin] + (["log_ppm_zona", "log_precio_zona"] if con_referencia else [])
    preparacion = ColumnTransformer([
        ("num", make_pipeline(SimpleImputer(strategy="median"), StandardScaler()), numericas),
        ("cat", make_pipeline(SimpleImputer(strategy="most_frequent"),
                              OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=C.MIN_FRECUENCIA, sparse_output=False)),
         CATEGORICAS),
    ]).set_output(transform="pandas")
    # «is None» y no «or»: un bosque sin entrenar no se puede evaluar como verdadero/falso (falla al pedir su longitud)
    modelo = regresor if regresor is not None else RandomForestRegressor(arboles, min_samples_leaf=hoja, random_state=semilla, n_jobs=n_jobs)
    pasos = [("variables", FunctionTransformer(agregar))]
    if con_referencia:
        pasos.append(("referencia", ReferenciaZona(semilla=semilla)))
    pipe = Pipeline([*pasos, ("preparacion", preparacion), ("modelo", modelo)])
    # El precio tiene una cola larga (de 20 millones a 10.000 millones): con el logaritmo el modelo aprende errores
    # en porcentaje y no en pesos, y no descuida los inmuebles baratos.
    return TransformedTargetRegressor(regressor=pipe, func=np.log1p, inverse_func=np.expm1)


# Más área o más baños nunca deben bajar el precio: el boosting puede recibir esa regla; el bosque no.
MONOTONO = {"num__surface_total": 1, "num__log_m2": 1, "num__bathrooms": 1}


def boosting_con_reglas(semilla=C.SEMILLA):
    return construir(sin=["m2_por_bano"], regresor=HistGradientBoostingRegressor(
        learning_rate=0.05, max_leaf_nodes=127, min_samples_leaf=20, max_iter=1000, monotonic_cst=MONOTONO, random_state=semilla))


def construir_final(n_jobs=None, peso_bosque=C.PESO_BOSQUE, semilla=C.SEMILLA):
    """El modelo que usa la app: el promedio de un bosque aleatorio (más preciso) y un boosting con reglas (coherente).
    Solo con el bosque, en 9 de cada 100 casos agregar un baño bajaba el precio; con el promedio, en 1 de cada 1.000,
    a cambio de ~0,7 puntos de error (experimento 11)."""
    return VotingRegressor([("bosque", construir(sin=["m2_por_bano"], n_jobs=n_jobs, semilla=semilla)),
                            ("boosting_con_reglas", boosting_con_reglas(semilla))], weights=[peso_bosque, 1 - peso_bosque])
