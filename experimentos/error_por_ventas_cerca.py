"""Experimento 12: ¿cuánto empeora el error cuando hay pocas ventas cerca?

Para cada venta de prueba (las que el modelo nunca vio) se cuentan las ventas de ENTRENAMIENTO del mismo tipo a menos de
1,5 km, que es lo mismo que ve la app, y se agrupa el error del modelo guardado según ese conteo y según la distancia a la
venta más cercana. De aquí salen los umbrales de la API: sin ninguna venta cerca no se da precio; con menos de 10, se avisa.

    PYTHONPATH=src .venv/bin/python experimentos/error_por_ventas_cerca.py
"""
import joblib
import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree

from precio_vivienda import config as C
from precio_vivienda.evaluacion import separar

RADIO_TIERRA_KM = 6371.0

df = pd.read_csv(C.LIMPIOS)
X_ent, X_pru, y_ent, y_pru = separar(df)
pred = joblib.load(C.MODELO / "modelo.joblib").predict(X_pru)
err = np.abs(pred - y_pru.to_numpy()) / y_pru.to_numpy() * 100

cuenta, cercana = np.zeros(len(X_pru), int), np.zeros(len(X_pru))
for tipo in X_pru["property_type"].unique():
    e, m = X_ent[X_ent.property_type == tipo], (X_pru.property_type == tipo).to_numpy()
    arbol = BallTree(np.radians(e[["lat", "lon"]].to_numpy()), metric="haversine")
    q = np.radians(X_pru.loc[m, ["lat", "lon"]].to_numpy())
    cuenta[m] = arbol.query_radius(q, r=1.5 / RADIO_TIERRA_KM, count_only=True)
    cercana[m] = arbol.query(q, k=1)[0][:, 0] * RADIO_TIERRA_KM

r = pd.DataFrame({"err": err, "n": cuenta, "km": cercana, "dentro20": err <= 20})


def resumen(grupos):
    g = r.groupby(grupos, observed=True).agg(ventas=("err", "size"), error_mediano=("err", "median"), dentro_20=("dentro20", "mean"))
    g["error_mediano"] = g.error_mediano.round(1)
    g["dentro_20"] = (g.dentro_20 * 100).round(0)
    g["% de la prueba"] = (g.ventas / len(r) * 100).round(1)
    return g.to_string()


print("Ventas del mismo tipo a menos de 1,5 km:")
print(resumen(pd.cut(r.n, [-1, 0, 4, 9, 19, 49, 99, 10**9], labels=["0", "1–4", "5–9", "10–19", "20–49", "50–99", "100 o más"])))
print("\nDistancia a la venta de entrenamiento más cercana del mismo tipo:")
print(resumen(pd.cut(r.km, [0, 1.5, 3, 5, 10, 1e9], labels=["< 1,5 km", "1,5–3 km", "3–5 km", "5–10 km", "> 10 km"], include_lowest=True)))
print(f"\nTodas: {len(r)} ventas, error mediano {r.err.median():.1f} %")
