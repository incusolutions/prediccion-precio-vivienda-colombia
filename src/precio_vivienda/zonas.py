"""Precio por m² de referencia: la regla simple «precio por m² típico de la zona y el tipo × m²».

Sirve para dos cosas, con el MISMO cálculo:
  - comparar el modelo con lo que haría cualquiera (evaluacion.py);
  - explicar cada estimación en la API: «en esta zona el m² se ofrece a X; el modelo ajusta a Y».

La zona es una cuadrícula de ~1 km (latitud y longitud redondeadas a 0,01°). Si la zona tiene menos de 5 ventas de ese
tipo se usa la ciudad (10 o más), luego el tipo en todo el país y por último todas las ventas. Se calcula SOLO con las
ventas de entrenamiento.
"""
import json

import numpy as np
import pandas as pd

MIN_ZONA, MIN_CIUDAD = 5, 10
NIVELES = {"zona": "la zona (~1 km)", "ciudad": "la ciudad", "tipo": "todo el país", "todo": "todas las ventas"}


def celda(lat, lon):
    """La clave de la zona de ~1 km (misma regla para tablas y consultas)."""
    return np.round(np.asarray(lat, float), 2).astype(str).astype(object) + "_" + np.round(np.asarray(lon, float), 2).astype(str).astype(object)


class PrecioPorZona:
    def __init__(self, zonas, ciudades, tipos, todo):
        self.zonas, self.ciudades, self.tipos, self.todo = zonas, ciudades, tipos, todo

    @classmethod
    def desde_ventas(cls, X, y):
        e = pd.DataFrame({"celda": celda(X["lat"], X["lon"]), "l3": X["l3"].to_numpy(), "tipo": X["property_type"].to_numpy(),
                          "ppm": np.asarray(y, float) / X["surface_total"].to_numpy()})

        def tabla(claves, minimo):
            g = e.groupby(claves)["ppm"].agg(["median", "size"])
            g = g[g["size"] >= minimo]
            return {"|".join(map(str, k)): (float(m), int(n)) for k, m, n in zip(g.index, g["median"], g["size"])}

        tipos = {t: (float(m), int(n)) for t, m, n in zip(*[e.groupby("tipo")["ppm"].agg(["median", "size"]).reset_index()[c]
                                                              for c in ("tipo", "median", "size")])}
        return cls(tabla(["celda", "tipo"], MIN_ZONA), tabla(["l3", "tipo"], MIN_CIUDAD), tipos,
                   (float(e["ppm"].median()), len(e)))

    def consultar(self, lat, lon, ciudad, tipo):
        """(precio por m², nivel, ventas que lo respaldan) para un inmueble."""
        clave = f"{celda([lat], [lon])[0]}|{tipo}"
        if clave in self.zonas:
            return (*self.zonas[clave][:1], "zona", self.zonas[clave][1])
        if f"{ciudad}|{tipo}" in self.ciudades:
            m, n = self.ciudades[f"{ciudad}|{tipo}"]
            return m, "ciudad", n
        if tipo in self.tipos:
            m, n = self.tipos[tipo]
            return m, "tipo", n
        return self.todo[0], "todo", self.todo[1]

    def estimar(self, X):
        """Precio de la regla para cada fila de X (pesos)."""
        ppm = [self.consultar(la, lo, c, t)[0] for la, lo, c, t in zip(X["lat"], X["lon"], X["l3"], X["property_type"])]
        return np.asarray(ppm) * X["surface_total"].to_numpy(float)

    def guardar(self, ruta):
        ruta.write_text(json.dumps({"zonas": self.zonas, "ciudades": self.ciudades, "tipos": self.tipos, "todo": self.todo},
                                   ensure_ascii=False), encoding="utf-8")

    @classmethod
    def cargar(cls, ruta):
        d = json.loads(ruta.read_text(encoding="utf-8"))
        tupla = lambda t: {k: tuple(v) for k, v in t.items()}
        return cls(tupla(d["zonas"]), tupla(d["ciudades"]), tupla(d["tipos"]), tuple(d["todo"]))


# ---------------------------------------------------------------------------------------------- como variable del modelo
from sklearn.base import BaseEstimator, TransformerMixin          # noqa: E402
from sklearn.model_selection import KFold                         # noqa: E402


class ReferenciaZona(BaseEstimator, TransformerMixin):
    """Agrega al modelo el precio por m² de referencia (zona y tipo) como variable, SIN fuga de datos:
    al entrenar, cada venta recibe la referencia calculada con las DEMÁS (por pliegues), para que no vea su propio precio;
    al predecir se usa la tabla de todas las ventas de entrenamiento.
    `y_en_log`: el objetivo llega como log1p(precio) (así lo pasa TransformedTargetRegressor)."""

    def __init__(self, pliegues=5, semilla=42, y_en_log=True):
        self.pliegues, self.semilla, self.y_en_log = pliegues, semilla, y_en_log

    def _precio(self, y):
        y = np.asarray(y, float)
        return np.expm1(y) if self.y_en_log else y

    @staticmethod
    def _agregar(X, ppm):
        ppm = np.asarray(ppm, float)
        return X.assign(log_ppm_zona=np.log(ppm), log_precio_zona=np.log(ppm * X["surface_total"].to_numpy(float)))

    def fit(self, X, y):
        self.tabla_ = PrecioPorZona.desde_ventas(X, self._precio(y))
        return self

    def transform(self, X):
        return self._agregar(X, self.tabla_.estimar(X) / X["surface_total"].to_numpy(float))

    def fit_transform(self, X, y=None, **_):
        self.fit(X, y)
        precio, ppm = self._precio(y), np.empty(len(X))
        for entrena, aparte in KFold(self.pliegues, shuffle=True, random_state=self.semilla).split(X):
            tabla = PrecioPorZona.desde_ventas(X.iloc[entrena], precio[entrena])
            ppm[aparte] = tabla.estimar(X.iloc[aparte]) / X["surface_total"].iloc[aparte].to_numpy(float)
        return self._agregar(X, ppm)
