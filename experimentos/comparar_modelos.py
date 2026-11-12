"""Precisión contra peso: ¿qué modelo se puede publicar? (experimento 8 de RESULTADOS.md)

Para cada candidato, con las mismas entradas y variables del modelo final: error con validación cruzada SOLO sobre el
entrenamiento, peso en disco (normal y comprimido) y tiempo de carga y de predicción de una vivienda.

Uso (desde la raíz del proyecto):
    python experimentos/comparar_modelos.py              # ~10 minutos (el primero es el modelo grande)
    python experimentos/comparar_modelos.py --rapido     # 20.000 ventas y sin el modelo grande, para probar
Escribe experimentos/comparar_modelos.csv.
"""
import sys
import tempfile
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.model_selection import cross_val_predict

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from precio_vivienda import config as C                         # noqa: E402
from precio_vivienda.evaluacion import pliegues, separar        # noqa: E402
from precio_vivienda.modelo import construir                    # noqa: E402

S = C.SEMILLA
CANDIDATOS = {
    "Bosque 150 árboles, hoja 1": lambda: RandomForestRegressor(150, min_samples_leaf=1, random_state=S),
    "Bosque 50 árboles, hoja 3 (elegido)": lambda: RandomForestRegressor(50, min_samples_leaf=3, random_state=S),
    "Bosque 150 árboles, hoja 5": lambda: RandomForestRegressor(150, min_samples_leaf=5, random_state=S),
    "Bosque 150 árboles, hoja 10": lambda: RandomForestRegressor(150, min_samples_leaf=10, random_state=S),
    "Boosting 127 hojas": lambda: HistGradientBoostingRegressor(learning_rate=0.05, max_leaf_nodes=127, min_samples_leaf=20,
                                                                max_iter=1000, random_state=S),
    "Boosting 63 hojas": lambda: HistGradientBoostingRegressor(learning_rate=0.05, max_leaf_nodes=63, max_iter=600, random_state=S),
}

if __name__ == "__main__":
    rapido = "--rapido" in sys.argv
    df = pd.read_csv(C.LIMPIOS)
    if rapido:
        df = df.sample(20_000, random_state=S)
        CANDIDATOS.pop("Bosque 150 árboles, hoja 1")
    X_ent, _, y_ent, _ = separar(df)
    y = np.asarray(y_ent, float)
    filas = []
    with tempfile.TemporaryDirectory() as carpeta:
        for nombre, fabrica in CANDIDATOS.items():
            print(f"{time.strftime('%H:%M:%S')} {nombre}...", flush=True)
            fuera = cross_val_predict(construir(regresor=fabrica()), X_ent, y_ent, cv=pliegues(), n_jobs=-1)
            modelo = construir(regresor=fabrica()).fit(X_ent, y_ent)
            normal, comprimido = Path(carpeta) / "m.joblib", Path(carpeta) / "z.joblib"
            joblib.dump(modelo, normal)
            joblib.dump(modelo, comprimido, compress=3)
            t = time.time()
            cargado = joblib.load(comprimido)
            carga = time.time() - t
            una = X_ent.iloc[[0]]
            tiempos = []
            for _ in range(20):
                t = time.time()
                cargado.predict(una)
                tiempos.append(time.time() - t)
            filas.append({"modelo": nombre, "error_pct_mediano": np.median(np.abs(fuera - y) / y) * 100,
                          "error_medio_millones": np.abs(fuera - y).mean() / 1e6, "peso_MB": normal.stat().st_size / 1e6,
                          "comprimido_MB": comprimido.stat().st_size / 1e6, "carga_s": carga, "prediccion_ms": np.median(tiempos) * 1000})
    tabla = pd.DataFrame(filas).round(2)
    tabla.to_csv(Path(__file__).with_suffix(".csv"), index=False)
    print("\n" + tabla.to_string(index=False) + ("\n(--rapido: con 20.000 ventas; los números no son los del README)" if rapido else ""))
