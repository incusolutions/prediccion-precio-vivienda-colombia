"""Cómo se mide: reparto, métricas, comparación con reglas simples y el rango de predicción."""
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import KFold, train_test_split

from . import config as C
from .modelo import ENTRADAS
from .zonas import PrecioPorZona

BANDAS = [0, 150, 250, 400, 700, 1500, np.inf]                   # millones de pesos
NOMBRES_BANDAS = ["<150M", "150-250", "250-400", "400-700", "700-1500", ">1500"]


def separar(df):
    """La prueba (25 %) se aparta AL INICIO y no se toca hasta la evaluación final."""
    return train_test_split(df[ENTRADAS], df[C.OBJETIVO], test_size=C.PRUEBA, random_state=C.SEMILLA)


def pliegues():
    return KFold(C.PLIEGUES, shuffle=True, random_state=C.SEMILLA)


def metricas(pred, real):
    pred, real = np.asarray(pred, float), np.asarray(real, float)
    err = np.abs(pred - real) / real * 100
    return {"mae": float(mean_absolute_error(real, pred)), "rmse": float(np.sqrt(mean_squared_error(real, pred))),
            "r2": float(r2_score(real, pred)), "error_pct_mediano": float(np.median(err)), "error_pct_medio": float(err.mean()),
            "dentro_10": float((err <= 10).mean()), "dentro_20": float((err <= 20).mean()), "dentro_30": float((err <= 30).mean()),
            "sesgo_mediano": float(np.median(pred / real))}


def banda(precios):
    return pd.Series(pd.cut(pd.Series(np.asarray(precios, float)) / 1e6, BANDAS, labels=NOMBRES_BANDAS), dtype="object")


def por_rango(pred, real):
    """Error mediano en % según el precio REAL."""
    real = np.asarray(real, float)
    err = np.abs(np.asarray(pred, float) - real) / real * 100
    t = pd.DataFrame({"rango": banda(real), "e": err}).groupby("rango", sort=False)["e"].agg(["size", "median"])
    return t.reindex([n for n in NOMBRES_BANDAS if n in t.index]).rename(columns={"size": "casos", "median": "error_pct_mediano"})


# ---------------------------------------------------------------------------------------------- reglas simples
def promedio_por_zona(X_ent, y_ent, X):
    """La regla que cualquiera haría en una hoja de cálculo: precio por m² típico (mediana) de la zona de ~1 km y el tipo,
    por los m² (con respaldo en la ciudad, el tipo y todo; ver zonas.py, que también usa la API para explicar)."""
    return PrecioPorZona.desde_ventas(X_ent, y_ent).estimar(X)


def promedio_por_ciudad(X_ent, y_ent, X):
    """Igual, pero solo con la ciudad y el tipo (sin la zona)."""
    e = X_ent.assign(ppm=np.asarray(y_ent, float) / X_ent["surface_total"])
    g = e.groupby(["l3", "property_type"])["ppm"].agg(["median", "size"])
    ppm = X.join(g[g["size"] >= 10]["median"].rename("m"), on=["l3", "property_type"])["m"]
    ppm = ppm.fillna(X["property_type"].map(e.groupby("property_type")["ppm"].median())).fillna(e["ppm"].median())
    return (X["surface_total"] * ppm).to_numpy()


# ---------------------------------------------------------------------------------------------- rango de predicción
def rango_desde_validacion(pred_fuera_de_muestra, real):
    """Cuantiles 5 % y 95 % de (real ÷ estimado), por rango de la ESTIMACIÓN (lo único que se conoce al predecir).
    Se calcula con predicciones de validación cruzada del entrenamiento: nunca con la prueba."""
    pred = np.asarray(pred_fuera_de_muestra, float)
    cociente = pd.DataFrame({"banda": banda(pred), "r": np.asarray(real, float) / pred})
    q = cociente.groupby("banda")["r"].quantile([0.05, 0.95]).unstack()
    return {"descripcion": "Precio real ÷ estimado: cuantiles 5 % y 95 % por rango de la estimación (validación cruzada del "
                           "entrenamiento). Rango = estimado × [q05, q95]; contiene el precio real ~90 % de las veces.",
            "bandas": [{"banda": n, "desde_millones": BANDAS[i], "hasta_millones": None if np.isinf(BANDAS[i + 1]) else BANDAS[i + 1],
                        "q05": round(float(q.loc[n, 0.05]), 4), "q95": round(float(q.loc[n, 0.95]), 4)}
                       for i, n in enumerate(NOMBRES_BANDAS) if n in q.index]}


def aplicar_rango(pred, rango):
    """(bajo, alto) para cada estimación."""
    pred = np.asarray(pred, float)
    q = {b["banda"]: (b["q05"], b["q95"]) for b in rango["bandas"]}
    bandas = banda(pred)
    bajo = np.array([p * q[b][0] for p, b in zip(pred, bandas)])
    alto = np.array([p * q[b][1] for p, b in zip(pred, bandas)])
    return bajo, alto


# ---------------------------------------------------------------------------------------------- qué pesa más
GRUPOS = {"Área": ["surface_total"], "Ubicación exacta": ["lat", "lon"], "Ciudad": ["l3"], "Baños": ["bathrooms"],
          "Tipo de inmueble": ["property_type"]}


def importancia(modelo, X, y, repeticiones=3, semilla=C.SEMILLA):
    """Cuánto empeora el modelo si se desordena cada dato (por permutación): mientras más empeora, más pesa ese dato.
    La latitud y la longitud se desordenan juntas (son una sola cosa: la ubicación)."""
    azar = np.random.default_rng(semilla)
    y = np.asarray(y, float)
    base = metricas(modelo.predict(X), y)
    filas = []
    for nombre, columnas in GRUPOS.items():
        mae, pct = [], []
        for _ in range(repeticiones):
            desordenado = X.copy()
            desordenado[columnas] = X[columnas].to_numpy()[azar.permutation(len(X))]
            m = metricas(modelo.predict(desordenado), y)
            mae.append(m["mae"] - base["mae"])
            pct.append(m["error_pct_mediano"] - base["error_pct_mediano"])
        filas.append({"variable": nombre, "columnas": columnas, "aumento_error_medio": float(np.mean(mae)),
                      "aumento_error_pct_mediano": float(np.mean(pct))})
    return sorted(filas, key=lambda f: -f["aumento_error_medio"])



# ---------------------------------------------------------------------------------------------- baños comunes por área
def banos_comunes(X):
    """Por tipo y rango de área: cuántas ventas hay con cada número de baños y el máximo «común» (ver config)."""
    X = X.assign(banda=pd.cut(X["surface_total"], C.BORDES_AREA, include_lowest=True))
    tabla = {}
    for tipo, t in X.groupby("property_type"):
        filas = []
        for banda, g in t.groupby("banda", observed=True):
            n = g["bathrooms"].dropna().astype(int).value_counts().sort_index()
            comunes = [int(b) for b, c in n.items() if c >= C.BANOS_MIN_VENTAS and c / n.sum() >= C.BANOS_MIN_PCT]
            filas.append({"desde": float(banda.left), "hasta": float(banda.right), "ventas": int(n.sum()),
                          "maximo": max(comunes) if comunes else None, "por_banos": {str(b): int(c) for b, c in n.items()}})
        tabla[tipo] = filas
    return tabla


def maximo_banos(tabla, tipo, area):
    """El máximo de baños común para ese tipo y esa área (None si no se sabe)."""
    for f in tabla.get(tipo, []):
        if f["desde"] <= area <= f["hasta"]:
            return f["maximo"]
    return None
