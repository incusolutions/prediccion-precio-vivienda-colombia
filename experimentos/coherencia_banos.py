"""¿Responde el modelo con sentido a los baños y al área? (experimento 11 de RESULTADOS.md)

Origen: en Bucaramanga (El Prado), un apartamento de 94 m² valía 323 M con 2 baños y 296 M con 3, aunque en los datos de
la zona y del país más baños es más caro. Para cada variante se mide:
  - el error con validación cruzada (solo entrenamiento), como siempre;
  - la COHERENCIA, en ventas de validación (sin usar sus precios): en qué % de los casos agregar un baño baja el precio
    más de 5 %, cuánto sube en la mediana, y lo mismo al agregar 10 m².
Uso (desde la raíz):  python experimentos/coherencia_banos.py [promedio]   (con un texto: solo esas variantes)
"""
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor, VotingRegressor
from sklearn.model_selection import cross_val_predict, train_test_split

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from precio_vivienda import config as C                         # noqa: E402
from precio_vivienda.evaluacion import pliegues, separar        # noqa: E402
from precio_vivienda.modelo import construir                    # noqa: E402

S = C.SEMILLA
MONOTONO = {"num__surface_total": 1, "num__log_m2": 1, "num__bathrooms": 1}     # más área o más baños: nunca más barato
def boosting_con_reglas():
    return construir(sin=["m2_por_bano"], regresor=HistGradientBoostingRegressor(
        learning_rate=0.05, max_leaf_nodes=127, min_samples_leaf=20, max_iter=1000, monotonic_cst=MONOTONO, random_state=S))


def promedio(peso_bosque):
    """Promedio del bosque (sin «m² por baño») y el boosting con reglas, con ese peso para el bosque."""
    return VotingRegressor([("bosque", construir(sin=["m2_por_bano"])), ("boosting", boosting_con_reglas())],
                           weights=[peso_bosque, 1 - peso_bosque])


VARIANTES = {
    "actual (bosque, hoja 3)": lambda: construir(),
    "bosque sin «m² por baño»": lambda: construir(sin=["m2_por_bano"]),
    "bosque suave (150 árboles, hoja 10)": lambda: construir(arboles=150, hoja=10),
    "bosque suave sin «m² por baño»": lambda: construir(arboles=150, hoja=10, sin=["m2_por_bano"]),
    "boosting con reglas (más área y baños nunca bajan)": boosting_con_reglas,
    "promedio 50 % bosque + 50 % boosting con reglas": lambda: promedio(0.5),
    "promedio 30 % bosque + 70 % boosting con reglas": lambda: promedio(0.3),
}


def coherencia(modelo, X):
    """Sin precios: cómo cambia la estimación al agregar un baño (de 1 a 4) y al agregar 10 m²."""
    cambios = []
    for b in (1, 2, 3):
        a, d = X.assign(bathrooms=float(b)), X.assign(bathrooms=float(b + 1))
        cambios.append(modelo.predict(d) / modelo.predict(a) - 1)
    banos = np.concatenate(cambios)
    area = modelo.predict(X.assign(surface_total=np.minimum(X["surface_total"] + 10, C.M2_MAX))) / modelo.predict(X) - 1
    return {"baño_baja_mas_5pct": (banos < -0.05).mean() * 100, "baño_baja_algo": (banos < 0).mean() * 100,
            "efecto_mediano_baño": np.median(banos) * 100,
            "area_baja_mas_5pct": (area < -0.05).mean() * 100, "efecto_mediano_10m2": np.median(area) * 100}


if __name__ == "__main__":
    X, _, y, _ = separar(pd.read_csv(C.LIMPIOS))
    y = np.asarray(y, float)
    X_a, X_b, y_a, _ = train_test_split(X, y, test_size=0.2, random_state=S)       # coherencia: entrena en A, mira B
    muestra = X_b.sample(3000, random_state=S)
    filas = {}
    solo = sys.argv[1:]                                       # p. ej. «promedio»: correr solo las variantes que lo contengan
    for nombre, fabrica in VARIANTES.items():
        if solo and not any(t in nombre for t in solo):
            continue
        t = time.time()
        print(f"{time.strftime('%H:%M:%S')} {nombre}...", flush=True)
        fuera = cross_val_predict(fabrica(), X, y, cv=pliegues(), n_jobs=-1)
        e = np.abs(fuera - y) / y * 100
        filas[nombre] = {"error_pct_mediano": np.median(e), "dentro_20": (e <= 20).mean() * 100,
                         **coherencia(fabrica().fit(X_a, y_a), muestra)}
        print(f"   listo en {time.time() - t:.0f} s", flush=True)
    tabla = pd.DataFrame(filas).T.round(2)
    tabla.to_csv(Path(__file__).with_suffix(".csv"), mode="a" if solo else "w", header=not solo)
    pd.set_option("display.width", 200)
    print("\n" + tabla.to_string())
