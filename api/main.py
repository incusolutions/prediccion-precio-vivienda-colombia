"""API del estimador de precios de vivienda.

    .venv/bin/uvicorn api.main:app --reload        # desde la raíz del proyecto; documentación en http://127.0.0.1:8000/docs

Rutas:
    POST /estimar    los 6 datos del inmueble → estimado, rango (90 %), explicación y avisos
    POST /curva      el estimado para varias áreas en el mismo lugar («¿y si fuera más grande?»)
    GET  /opciones   tipos de inmueble, ciudades con suficientes datos (con su centro) y área permitida
    GET  /modelo     qué tan confiable es: error, comparación con reglas simples, precisión por rango, límites
    GET  /salud      el servidor está vivo y el modelo cargado

El modelo se lee de modelos/precio_vivienda/ (o de la carpeta en la variable MODELO_DIR) al iniciar.
"""
import json
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from precio_vivienda import config as C                         # noqa: E402
from precio_vivienda.prediccion import Estimador                # noqa: E402

CARO = 1_500_000_000                                             # por encima, el error mediano sube a ~24 %
EJEMPLO = {"tipo": "Apartamento", "ciudad": "Bogotá D.C", "lat": 4.676, "lon": -74.048, "area_m2": 80, "banos": 2}
LIMITES = ["Son precios de oferta de 2019 y 2020 (lo que pedía el vendedor), no de cierre ni actuales.",
           "El modelo no conoce el estrato, el estado, el piso ni los acabados.",
           "Los inmuebles de más de 1.500 millones se estiman con más error.",
           "Datos de una sola fuente: anuncios de Properati."]
estado = {}


@asynccontextmanager
async def ciclo_de_vida(_app):
    carpeta = Path(os.environ.get("MODELO_DIR", C.MODELO))
    estado["estimador"] = Estimador(carpeta)                     # se carga UNA vez, no en cada petición
    estado["ciudades"] = json.loads((carpeta / "ciudades.json").read_text(encoding="utf-8"))
    yield
    estado.clear()


app = FastAPI(title="Precio de vivienda en Colombia", version="1.0.0", lifespan=ciclo_de_vida,
              description="Estima el precio de venta de apartamentos, casas, oficinas y locales en Colombia, con un rango "
                          "que contiene el precio real 9 de cada 10 veces. Entrenado con 128.634 ventas de Properati (2019-2020).")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST"], allow_headers=["*"])


# ---------------------------------------------------------------------------------------------- esquemas
class Inmueble(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [EJEMPLO]})
    tipo: str = Field(description=f"Uno de: {', '.join(C.TIPOS)}")
    ciudad: str = Field(description="Ciudad o municipio, como en GET /opciones (otras se aceptan, con menos precisión)")
    lat: float = Field(description="Latitud del inmueble")
    lon: float = Field(description="Longitud del inmueble")
    area_m2: float = Field(description=f"Área total en m², entre {C.M2_MIN} y {C.M2_MAX:,}".replace(",", "."))
    banos: float | None = Field(default=None, description="Número de baños (opcional)")


class Rango(BaseModel):
    bajo: int
    alto: int
    confianza: float = Field(description="Proporción de veces que el precio real cae en el rango (medida en la prueba)")


class Explicacion(BaseModel):
    precio_m2_referencia: int = Field(description="Precio por m² típico (mediana) de los inmuebles de ese tipo en la referencia")
    nivel: str = Field(description="De dónde sale la referencia: zona (~1 km), ciudad, tipo (todo el país) o todo")
    referencia_de: str = Field(description="La referencia en palabras, p. ej. «la zona (~1 km)»")
    ventas_referencia: int = Field(description="Cuántas ventas respaldan la referencia")
    precio_referencia: int = Field(description="Lo que daría la regla simple: precio por m² de referencia × área")
    ajuste_modelo_pct: float = Field(description="Cuánto corrige el modelo a la regla simple, en %")


class Estimacion(BaseModel):
    estimado: int = Field(description="Precio estimado en pesos colombianos")
    rango: Rango
    explicacion: Explicacion | None = Field(default=None, description="De la regla simple al modelo")
    avisos: list[str] = Field(description="Por qué esta estimación puede ser menos segura (vacío si no hay nada que advertir)")


@app.exception_handler(RequestValidationError)
async def datos_invalidos(_request: Request, error: RequestValidationError):
    """Los errores de formato (falta un campo, un texto donde va un número) también en español."""
    campos = ", ".join(str(e["loc"][-1]) for e in error.errors())
    return JSONResponse(status_code=422, content={"detail": f"Datos inválidos o faltantes en: {campos}"})


# ---------------------------------------------------------------------------------------------- rutas
@app.post("/estimar", response_model=Estimacion, summary="Estimar el precio de un inmueble")
def estimar(inmueble: Inmueble):
    entrada = {"property_type": inmueble.tipo, "l3": inmueble.ciudad, "lat": inmueble.lat, "lon": inmueble.lon,
               "surface_total": inmueble.area_m2, "bathrooms": inmueble.banos}
    try:
        r = estado["estimador"].estimar(entrada)[0]
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    avisos = []
    if r["estimado"] > CARO:
        avisos.append("En inmuebles de más de 1.500 millones el modelo se equivoca más (error mediano ~24 %).")
    if inmueble.ciudad not in {c["ciudad"] for c in estado["ciudades"]}:
        avisos.append(f"Hay pocas ventas de «{inmueble.ciudad}» en los datos: la estimación se apoya sobre todo en las coordenadas.")
    if inmueble.banos is None:
        avisos.append("Sin el número de baños se usa el valor típico: la estimación es un poco menos precisa.")
    cobertura = estado["estimador"].rango.get("cobertura_en_prueba", 0.9)
    e = estado["estimador"].explicar(entrada, r["estimado"])
    explicacion = Explicacion(**{**e, "precio_m2_referencia": round(e["precio_m2_referencia"]), "precio_referencia": round(e["precio_referencia"]),
                                 "ajuste_modelo_pct": round(e["ajuste_modelo_pct"], 1)}) if e else None
    return Estimacion(estimado=round(r["estimado"]), avisos=avisos, explicacion=explicacion,
                      rango=Rango(bajo=round(r["bajo"]), alto=round(r["alto"]), confianza=round(cobertura, 3)))


class PuntoCurva(BaseModel):
    area_m2: float
    estimado: int
    bajo: int
    alto: int


@app.post("/curva", response_model=list[PuntoCurva], summary="El estimado para varias áreas en el mismo lugar")
def curva(inmueble: Inmueble):
    """Con los demás datos iguales (tipo, ubicación y baños), el precio para áreas de un tercio a tres veces la del inmueble
    (dentro de 15–1.000 m²). Muestra que el precio no crece en línea recta con los m²."""
    entrada = {"property_type": inmueble.tipo, "l3": inmueble.ciudad, "lat": inmueble.lat, "lon": inmueble.lon,
               "surface_total": inmueble.area_m2, "bathrooms": inmueble.banos}
    try:
        puntos = estado["estimador"].curva(entrada)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    return [PuntoCurva(area_m2=p["area_m2"], estimado=round(p["estimado"]), bajo=round(p["bajo"]), alto=round(p["alto"])) for p in puntos]


@app.get("/opciones", summary="Tipos de inmueble, ciudades y área permitida")
def opciones():
    return {"tipos": C.TIPOS, "ciudades": estado["ciudades"], "area_m2": {"minima": C.M2_MIN, "maxima": C.M2_MAX}}


@app.get("/modelo", summary="Qué tan confiable es el modelo")
def modelo():
    f = estado["estimador"].ficha
    p = f["prueba"]
    return {"modelo": f.get("modelo"), "datos": f.get("datos"),
            "prueba": {"error_pct_mediano": round(p["error_pct_mediano"], 1), "dentro_20_pct": round(p["dentro_20"] * 100, 1),
                       "error_medio_millones": round(p["mae"] / 1e6, 1), "r2": round(p["r2"], 3)},
            "comparacion": [{"metodo": nombre, "error_pct_mediano": round(m["error_pct_mediano"], 1),
                             "dentro_20_pct": round(m["dentro_20"] * 100, 1)} for nombre, m in f["comparacion_prueba"].items()],
            "error_por_rango_de_precio": f.get("por_rango_pct_mediano"), "cobertura_rango": f.get("cobertura_rango"),
            "limites": LIMITES}


@app.get("/salud", summary="Estado del servicio")
def salud():
    return {"estado": "ok", "modelo_cargado": "estimador" in estado}
