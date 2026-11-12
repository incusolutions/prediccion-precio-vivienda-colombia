"""Entrena el modelo, lo mide y lo guarda en modelos/precio_vivienda/ (el que usa la API) y una copia en
modelos/versiones/<commit>/ (modelo.joblib, rango.json, ficha.json, ciudades.json,
zonas.json, vecindario.npz, banos_comunes.json, ajuste.json).

Pasos:
  1. aparta la prueba (25 %) al inicio;
  2. validación cruzada SOLO con el entrenamiento: su error y, con esas mismas predicciones, el rango de predicción;
  3. entrena con todo el entrenamiento y mide la prueba UNA vez (y la cobertura del rango);
  4. lo compara con dos reglas simples (precio por m² de la ciudad o de la zona) en la misma prueba.
Uso:  python scripts/entrenar.py      (~2 minutos)
"""
import json
import platform
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.model_selection import cross_val_predict

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from precio_vivienda import config as C                                                   # noqa: E402
from precio_vivienda.ajuste import calcular as calcular_ajuste                             # noqa: E402
from precio_vivienda.evaluacion import (aplicar_rango, banos_comunes, importancia, metricas, pliegues, por_rango,  # noqa: E402
                                        promedio_por_ciudad,
                                        promedio_por_zona, rango_desde_validacion, separar)
from precio_vivienda.modelo import ENTRADAS, construir_final                              # noqa: E402
from precio_vivienda.zonas import PrecioPorZona                                           # noqa: E402


def mostrar(nombre, m):
    print(f"  {nombre:42s} error mediano {m['error_pct_mediano']:5.1f} % | dentro del 20 %: {m['dentro_20'] * 100:4.1f} % | "
          f"error medio {m['mae'] / 1e6:6.1f} M | R² {m['r2']:.3f}")


def version_del_codigo():
    """El commit de git con que se entrena (con «-cambios» si hay código sin commit): así cada modelo sabe de dónde salió."""
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=C.RAIZ, capture_output=True, text=True, check=True).stdout.strip()
        cambios = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=C.RAIZ, capture_output=True,
                                 text=True, check=True).stdout.strip()
        return commit + ("-cambios" if cambios else "")
    except (OSError, subprocess.CalledProcessError):
        return "sin-git"


if __name__ == "__main__":
    if not C.LIMPIOS.exists():
        sys.exit(f"Falta {C.LIMPIOS}: corra primero python scripts/limpiar.py")
    df = pd.read_csv(C.LIMPIOS)
    X_ent, X_prueba, y_ent, y_prueba = separar(df)
    print(f"Datos: {len(df):,} ventas · entrenamiento {len(X_ent):,} · prueba {len(X_prueba):,} (apartada)")

    print("Validación cruzada (5 pliegues, solo entrenamiento)...", flush=True)
    fuera = cross_val_predict(construir_final(), X_ent, y_ent, cv=pliegues(), n_jobs=-1)
    validacion = metricas(fuera, y_ent)
    rango = rango_desde_validacion(fuera, y_ent)

    print("Entrenando con todo el entrenamiento...", flush=True)
    modelo = construir_final(n_jobs=-1).fit(X_ent, y_ent)
    pred = modelo.predict(X_prueba)
    prueba = metricas(pred, y_prueba)
    bajo, alto = aplicar_rango(pred, rango)
    real = np.asarray(y_prueba, float)
    rango["cobertura_en_prueba"] = round(float(((real >= bajo) & (real <= alto)).mean()), 4)

    reglas = {"Siempre el precio promedio": metricas(np.full(len(real), float(np.mean(y_ent))), real),
              "Precio por m² de la ciudad y el tipo": metricas(promedio_por_ciudad(X_ent, y_ent, X_prueba), real),
              "Precio por m² de la zona (~1 km) y el tipo": metricas(promedio_por_zona(X_ent, y_ent, X_prueba), real),
              "Modelo (bosque + boosting con reglas)": prueba}
    print("\nPrueba (una sola vez), comparado con reglas simples:")
    for nombre, m in reglas.items():
        mostrar(nombre, m)
    rangos = por_rango(pred, real)
    print("\nError mediano por rango de precio real:\n" + rangos.round(1).to_string())
    print(f"\nRango de predicción (5 %–95 %): contiene el precio real en el {rango['cobertura_en_prueba'] * 100:.1f} % de la prueba")

    print("\nQué pesa más (cuánto empeora el error mediano al desordenar cada dato, en la prueba):", flush=True)
    pesos = importancia(modelo, X_prueba, y_prueba)
    for f in pesos:
        print(f"  {f['variable']:18s} +{f['aumento_error_pct_mediano']:5.1f} puntos | +{f['aumento_error_medio'] / 1e6:6.1f} M de error medio")
    embudo = C.DATOS / "embudo.json"

    C.MODELO.mkdir(parents=True, exist_ok=True)
    joblib.dump(modelo, C.MODELO / "modelo.joblib", compress=3)
    (C.MODELO / "rango.json").write_text(json.dumps(rango, indent=2, ensure_ascii=False), encoding="utf-8")
    # Ciudades con suficientes ventas (las demás el modelo las agrupa): para el formulario y para centrar el mapa
    conteo = X_ent.groupby("l3").agg(ventas=("l3", "size"), lat=("lat", "median"), lon=("lon", "median"))
    conteo = conteo[conteo["ventas"] >= C.MIN_FRECUENCIA].sort_values("ventas", ascending=False)
    ciudades = [{"ciudad": c, "ventas": int(f.ventas), "lat": round(float(f.lat), 4), "lon": round(float(f.lon), 4)}
                for c, f in conteo.iterrows()]
    (C.MODELO / "ciudades.json").write_text(json.dumps(ciudades, indent=2, ensure_ascii=False), encoding="utf-8")
    PrecioPorZona.desde_ventas(X_ent, y_ent).guardar(C.MODELO / "zonas.json")      # para explicar cada estimación
    ajuste = calcular_ajuste(df.loc[X_ent.index, "start_date"])                      # a precios de hoy (IPVU del BanRep)
    (C.MODELO / "ajuste.json").write_text(json.dumps(ajuste, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Ajuste a {ajuste['fecha_indice_texto']}: ×{ajuste['factor']} ({ajuste['variacion_pct']:+.1f} %; "
          f"descontando la inflación {ajuste['variacion_real_pct']:+.1f} %) para anuncios de {ajuste['periodo_datos']}")
    # dónde hay ventas de cada tipo, de qué tamaño y a qué precio por m² (solo entrenamiento): para mostrar «lo que hay
    # en la zona», avisar si hay pocas parecidas cerca y proponer el área típica en la página
    np.savez_compressed(C.MODELO / "vecindario.npz", lat=X_ent["lat"].to_numpy(np.float32), lon=X_ent["lon"].to_numpy(np.float32),
                        tipo=X_ent["property_type"].map({t: i for i, t in enumerate(C.TIPOS)}).to_numpy(np.int8),
                        area=X_ent["surface_total"].to_numpy(np.float32),
                        ppm=(np.asarray(y_ent, float) / X_ent["surface_total"].to_numpy(float)).astype(np.float32),
                        banos=X_ent["bathrooms"].fillna(-1).to_numpy(np.int8))                       # -1 = sin dato
    # cuántos baños son comunes para cada tipo y área: la página no deja elegir más, la API avisa
    (C.MODELO / "banos_comunes.json").write_text(json.dumps(banos_comunes(X_ent), ensure_ascii=False, indent=1), encoding="utf-8")
    ficha = {"modelo": f"Promedio de un bosque aleatorio ({C.ARBOLES} árboles, {C.PESO_BOSQUE:.0%}) y un boosting con reglas de "
                       f"coherencia ({1 - C.PESO_BOSQUE:.0%}), sobre el logaritmo del precio",
             "entradas": ENTRADAS, "datos": {"ventas": len(df), "entrenamiento": len(X_ent), "prueba": len(X_prueba),
                                             "fuente": "Properati Data vía Kaggle (" + C.DATASET_KAGGLE + "), anuncios 2019-2020"},
             "validacion_cruzada": validacion, "prueba": prueba, "comparacion_prueba": reglas,
             "por_rango_pct_mediano": rangos["error_pct_mediano"].round(2).to_dict(),
             "cobertura_rango": rango["cobertura_en_prueba"], "semilla": C.SEMILLA, "importancia": pesos,
             "embudo": json.loads(embudo.read_text(encoding="utf-8")) if embudo.exists() else None,
             "versiones": {"python": platform.python_version(), "scikit-learn": sklearn.__version__, "pandas": pd.__version__},
             "creado": datetime.now().isoformat(timespec="seconds"),
             "aviso": "Precios de OFERTA de 2019-2020, no de venta ni actuales. Cargue con joblib solo modelos creados por usted."}
    ficha["version_codigo"] = version_del_codigo()
    (C.MODELO / "ficha.json").write_text(json.dumps(ficha, indent=2, ensure_ascii=False), encoding="utf-8")
    # una copia por versión del código, sin borrar las anteriores: para comparar o volver atrás sin reentrenar
    copia = C.MODELO.parent / "versiones" / ficha["version_codigo"]
    shutil.rmtree(copia, ignore_errors=True)
    shutil.copytree(C.MODELO, copia)
    print(f"Copia de esta versión en {copia.relative_to(C.RAIZ)}")
    print(f"\nGuardado en {C.MODELO}: modelo.joblib ({(C.MODELO / 'modelo.joblib').stat().st_size / 1e6:.0f} MB), rango.json, "
          f"ficha.json, ciudades.json ({len(ciudades)} ciudades), zonas.json, vecindario.npz, banos_comunes.json, ajuste.json")
