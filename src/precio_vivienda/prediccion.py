"""Usar el modelo entrenado: revisar la entrada y devolver la estimación con su rango (lo que usará la API)."""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from . import config as C
from .evaluacion import aplicar_rango
from .modelo import ENTRADAS
from .zonas import NIVELES, PrecioPorZona

LIMITES_COLOMBIA = {"lat": (-4.5, 13.5), "lon": (-82.0, -66.5)}     # incluye San Andrés


def validar(vivienda):
    """Errores de una entrada (lista vacía si está bien). Se aceptan los rangos con los que se entrenó el modelo."""
    errores = []
    faltan = [c for c in ENTRADAS if c not in vivienda or vivienda[c] in (None, "")]
    faltan = [c for c in faltan if c != "bathrooms"]                         # los baños pueden faltar: se imputan
    if faltan:
        return [f"Falta: {', '.join(faltan)}"]
    if vivienda["property_type"] not in C.TIPOS:
        errores.append(f"Tipo de inmueble no válido: use uno de estos: {', '.join(C.TIPOS)}")
    if not C.M2_MIN <= float(vivienda["surface_total"]) <= C.M2_MAX:
        errores.append(f"El área debe estar entre {C.M2_MIN} y {C.M2_MAX:,} m² (el rango con el que se entrenó)".replace(",", "."))
    for eje, (lo, hi) in LIMITES_COLOMBIA.items():
        if not lo <= float(vivienda[eje]) <= hi:
            errores.append(f"La {'latitud' if eje == 'lat' else 'longitud'} está fuera de Colombia")
    banos = vivienda.get("bathrooms")
    if banos not in (None, "") and not 0 <= float(banos) <= 20:
        errores.append("El número de baños debe estar entre 0 y 20")
    return errores


class Estimador:
    """Carga una vez el modelo, su rango y su ficha."""

    def __init__(self, carpeta=C.MODELO):
        carpeta = Path(carpeta)
        self.modelo = joblib.load(carpeta / "modelo.joblib")             # cargue solo modelos creados por usted
        self.rango = json.loads((carpeta / "rango.json").read_text(encoding="utf-8"))
        self.ficha = json.loads((carpeta / "ficha.json").read_text(encoding="utf-8"))
        zonas = carpeta / "zonas.json"
        self.zonas = PrecioPorZona.cargar(zonas) if zonas.exists() else None

    def estimar(self, viviendas):
        """viviendas: un diccionario o una lista. Devuelve una lista de {estimado, bajo, alto} en pesos."""
        lista = [viviendas] if isinstance(viviendas, dict) else list(viviendas)
        for v in lista:
            errores = validar(v)
            if errores:
                raise ValueError("; ".join(errores))
        X = pd.DataFrame([{c: v.get(c) for c in ENTRADAS} for v in lista])
        X[["lat", "lon", "surface_total", "bathrooms"]] = X[["lat", "lon", "surface_total", "bathrooms"]].astype(float)
        pred = self.modelo.predict(X)
        bajo, alto = aplicar_rango(pred, self.rango)
        return [{"estimado": float(p), "bajo": float(b), "alto": float(a)} for p, b, a in zip(pred, bajo, alto)]

    def explicar(self, vivienda, estimado):
        """De la regla simple al modelo: precio por m² de referencia, de dónde sale y cuánto ajusta el modelo."""
        if self.zonas is None:
            return None
        ppm, nivel, ventas = self.zonas.consultar(float(vivienda["lat"]), float(vivienda["lon"]), vivienda["l3"], vivienda["property_type"])
        referencia = ppm * float(vivienda["surface_total"])
        return {"precio_m2_referencia": ppm, "nivel": nivel, "referencia_de": NIVELES[nivel], "ventas_referencia": ventas,
                "precio_referencia": referencia, "ajuste_modelo_pct": (estimado / referencia - 1) * 100}

    def curva(self, vivienda, puntos=25):
        """El estimado (y su rango) para varias áreas en el mismo lugar, con los demás datos iguales: «¿y si fuera más grande?»."""
        area = float(vivienda["surface_total"])
        areas = np.unique(np.round(np.r_[np.geomspace(max(C.M2_MIN, area / 3), min(C.M2_MAX, area * 3), puntos), area]))
        r = self.estimar([{**vivienda, "surface_total": float(a)} for a in areas])
        return [{"area_m2": float(a), **x} for a, x in zip(areas, r)]
