"""De los 970.068 anuncios originales a las ventas que sirven para estimar un precio.

Los filtros, en orden (cada uno se cuenta en el «embudo»):
  1. ventas en pesos, con precio, m², ciudad y un tipo de inmueble útil;
  2. sin valores absurdos de área ni de precio;
  3. sin anuncios repetidos (mismas coordenadas, precio y área);
  4. con coordenadas (la ubicación del modelo).
"""
import pandas as pd

from . import config as C

COLUMNAS_ORIGINALES = ["operation_type", "currency", "property_type", "price", "surface_total", "lat", "lon",
                       "l3", "l4", "rooms", "bedrooms", "bathrooms", "start_date"]


def leer_original(ruta=C.ORIGINAL):
    """Solo las columnas que se usan (el texto de título y descripción pesa mucho y no se necesita)."""
    return pd.read_csv(ruta, usecols=COLUMNAS_ORIGINALES, low_memory=False)


def limpiar(df):
    """Devuelve (ventas limpias, embudo). El embudo es una lista de (paso, filas que quedan)."""
    embudo = [("Anuncios originales", len(df))]
    d = df[(df["operation_type"] == "Venta") & (df["currency"] == "COP") & (df["price"] > 0)
           & df["surface_total"].notna() & df["l3"].notna() & df["property_type"].isin(C.TIPOS)].copy()
    embudo.append(("Ventas en pesos con precio, m², ciudad y tipo útil", len(d)))

    d = d[d["surface_total"].between(C.M2_MIN, C.M2_MAX) & d["price"].between(C.PRECIO_MIN, C.PRECIO_MAX)].copy()
    embudo.append((f"Área entre {C.M2_MIN} y {C.M2_MAX:,} m² y precio entre {C.PRECIO_MIN / 1e6:.0f} y {C.PRECIO_MAX / 1e6:,.0f} millones", len(d)))

    # sin coordenadas, todas tendrían NaN y parecerían repetidas entre sí: se protegen en este paso y se quitan en el siguiente
    d = d[~d.duplicated(subset=C.CLAVE_REPETIDOS, keep="first") | d["lat"].isna()].copy()
    embudo.append(("Sin anuncios repetidos", len(d)))

    d = d.dropna(subset=["lat", "lon"]).copy()
    embudo.append(("Con coordenadas", len(d)))
    return d[C.COLUMNAS_LIMPIAS].reset_index(drop=True), embudo
