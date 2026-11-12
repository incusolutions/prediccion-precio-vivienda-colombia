"""¿Aprende mejor el modelo si recibe el precio por m² típico de la zona y el tipo? (experimento 10 de RESULTADOS.md)

Compara, con validación cruzada SOLO sobre el entrenamiento, el modelo actual contra el mismo modelo con la variable
de referencia (calculada sin fuga: cada venta la recibe calculada con las demás). Mira el error general, por tipo,
en casas pequeñas (60–100 m²) y un caso concreto: casa y apartamento de 80 m² en Cabecera (Bucaramanga).
Uso (desde la raíz):  python experimentos/referencia_zona.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import cross_val_predict

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from precio_vivienda import config as C                         # noqa: E402
from precio_vivienda.evaluacion import pliegues, separar        # noqa: E402
from precio_vivienda.modelo import construir                    # noqa: E402

if __name__ == "__main__":
    X, _, y, _ = separar(pd.read_csv(C.LIMPIOS))
    y = np.asarray(y, float)
    preds = {}
    for nombre, con in (("actual", False), ("con referencia de zona", True)):
        print(f"validación cruzada: {nombre}...", flush=True)
        preds[nombre] = cross_val_predict(construir(con_referencia=con), X, y, cv=pliegues(), n_jobs=-1)

    def resumen(m):
        filas = {}
        for nombre, p in preds.items():
            e = np.abs(p[m] - y[m]) / y[m] * 100
            filas[nombre] = {"casos": int(m.sum()), "error_pct_mediano": np.median(e), "dentro_20": (e <= 20).mean() * 100,
                             "error_medio_M": np.abs(p[m] - y[m]).mean() / 1e6}
        return pd.DataFrame(filas).T.round(2)

    todo = np.ones(len(y), bool)
    print("\nTODO:\n" + resumen(todo).to_string())
    for tipo in C.TIPOS:
        print(f"\n{tipo}:\n" + resumen((X["property_type"] == tipo).to_numpy()).to_string())
    casas = ((X["property_type"] == "Casa") & X["surface_total"].between(60, 100)).to_numpy()
    print("\nCasas de 60 a 100 m²:\n" + resumen(casas).to_string())
    bga = casas & (X["l3"] == "Bucaramanga").to_numpy()
    print("\nCasas de 60 a 100 m² en Bucaramanga:\n" + resumen(bga).to_string())

    print("\nCaso: 80 m², 2 baños, Cabecera (Bucaramanga), aprox. 7,1172 / -73,1076")
    caso = pd.DataFrame([{"property_type": t, "l3": "Bucaramanga", "lat": 7.1172, "lon": -73.1076, "surface_total": 80.0,
                          "bathrooms": 2.0} for t in ("Apartamento", "Casa")])
    for nombre, con in (("actual", False), ("con referencia de zona", True)):
        p = construir(con_referencia=con, n_jobs=-1).fit(X, y).predict(caso)
        print(f"  {nombre:24s} apartamento {p[0] / 1e6:5.0f} M | casa {p[1] / 1e6:5.0f} M ({(p[1] / p[0] - 1) * 100:+.0f} %)")
