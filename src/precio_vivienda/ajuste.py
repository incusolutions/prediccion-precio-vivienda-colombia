"""Llevar los precios del modelo a precios de hoy con el índice de precios de la vivienda usada (IPVU) del Banco de la
República (referencias/ipvu_banrep.csv).

El modelo aprendió con anuncios publicados entre marzo de 2019 y marzo de 2020. El índice «de entonces» es el promedio
del IPVU de esos trimestres, ponderado por cuántos anuncios se publicaron en cada uno; el factor es el último IPVU
dividido por ese promedio. Es un ajuste general, igual para todo el país.
"""
import pandas as pd

from . import config as C

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def leer_ipvu(ruta=C.IPVU):
    d = pd.read_csv(ruta, parse_dates=["periodo"])
    return d.assign(trimestre=d["periodo"].dt.to_period("Q")).set_index("trimestre")


def fecha_larga(f):
    return f"{MESES[f.month - 1]} de {f.year}"


def calcular(fechas_publicacion, ipvu=None):
    """El factor para llevar a hoy los precios de anuncios publicados en esas fechas."""
    ipvu = leer_ipvu() if ipvu is None else ipvu
    fechas = pd.to_datetime(pd.Series(fechas_publicacion), errors="coerce").dropna()
    peso = fechas.dt.to_period("Q").value_counts()
    falta = sorted(set(peso.index) - set(ipvu.index))
    if falta:
        raise ValueError(f"Al IPVU le faltan los trimestres {falta}")
    base_nominal = (ipvu.loc[peso.index, "ipvu_nominal"] * peso).sum() / peso.sum()
    base_real = (ipvu.loc[peso.index, "ipvu_real"] * peso).sum() / peso.sum()
    ultimo = ipvu.iloc[-1]
    factor = ultimo["ipvu_nominal"] / base_nominal
    return {"factor": round(float(factor), 4), "variacion_pct": round(float((factor - 1) * 100), 1),
            "variacion_real_pct": round(float((ultimo["ipvu_real"] / base_real - 1) * 100), 1),
            "fecha_indice": ultimo["periodo"].strftime("%Y-%m-%d"), "fecha_indice_texto": fecha_larga(ultimo["periodo"]),
            "periodo_datos": f"{fecha_larga(fechas.min())} a {fecha_larga(fechas.max())}",
            "fuente": "Índice de precios de la vivienda usada (IPVU), Banco de la República"}
