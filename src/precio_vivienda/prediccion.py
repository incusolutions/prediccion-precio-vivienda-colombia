"""Usar el modelo entrenado: revisar la entrada y devolver la estimación con su rango (lo que usará la API)."""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from . import config as C
from .evaluacion import aplicar_rango, maximo_banos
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
        ajuste = carpeta / "ajuste.json"
        self.ajuste = json.loads(ajuste.read_text(encoding="utf-8")) if ajuste.exists() else None
        banos = carpeta / "banos_comunes.json"
        self.banos_comunes = json.loads(banos.read_text(encoding="utf-8")) if banos.exists() else None
        vecindario = carpeta / "vecindario.npz"
        self.vecinos = dict(np.load(vecindario)) if vecindario.exists() else None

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

    def vecindario(self, lat, lon, tipo, area=None, radio_km=1.5):
        """Lo que hay en la zona: ventas de entrenamiento de ese tipo a menos de `radio_km`, su área y precio por m² típicos,
        cuántas tienen un área parecida (±30 %) a `area`, y un resumen de los otros tipos. Sirve para mostrar en qué se
        apoya la estimación y avisar cuando son pocas."""
        if self.vecinos is None or tipo not in C.TIPOS:
            return None
        v = self.vecinos
        km = np.hypot(v["lat"] - lat, (v["lon"] - lon) * np.cos(np.radians(lat))) * 111
        cerca = km < radio_km

        def resumen(i):
            m = cerca & (v["tipo"] == i)
            hay = int(m.sum()) >= 5
            return m, {"tipo": C.TIPOS[i], "ventas": int(m.sum()),
                       "area_tipica": float(np.median(v["area"][m])) if hay else None,
                       "precio_m2_tipico": float(np.median(v["ppm"][m])) if hay and "ppm" in v else None}

        propio, r = resumen(C.TIPOS.index(tipo))
        areas = v["area"][propio]
        parecidas = int(((areas >= area * 0.7) & (areas <= area * 1.3)).sum()) if area else None
        return {"radio_km": radio_km, "ventas_tipo": r["ventas"], "parecidas": parecidas,
                "area_parecida": [round(area * 0.7), round(area * 1.3)] if area else None,
                "area_tipica": r["area_tipica"], "precio_m2_tipico": r["precio_m2_tipico"],
                "otros": [resumen(i)[1] for i in range(len(C.TIPOS)) if C.TIPOS[i] != tipo]}

    def combinacion(self, lat, lon, tipo, area, banos, radio_km=1.5):
        """¿Qué tan común es este tipo con esta área y estos baños? Ventas del mismo tipo, área parecida (±30 %) y el mismo
        número de baños, en el país y cerca; y el máximo de baños común para esa área (ver evaluacion.banos_comunes)."""
        if self.vecinos is None or "banos" not in self.vecinos or tipo not in C.TIPOS or banos is None:
            return None
        v = self.vecinos
        igual = (v["tipo"] == C.TIPOS.index(tipo)) & (v["area"] >= area * 0.7) & (v["area"] <= area * 1.3) & (v["banos"] == int(banos))
        km = np.hypot(v["lat"] - lat, (v["lon"] - lon) * np.cos(np.radians(lat))) * 111
        maximo = maximo_banos(self.banos_comunes, tipo, area) if self.banos_comunes else None
        return {"ventas_pais": int(igual.sum()), "ventas_cerca": int((igual & (km < radio_km)).sum()), "maximo_comun": maximo}
