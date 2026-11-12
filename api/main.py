"""API del estimador de precios de vivienda.

    .venv/bin/uvicorn api.main:app --reload        # desde la raíz del proyecto
    http://127.0.0.1:8000        la página web (carpeta web/)
    http://127.0.0.1:8000/docs   la documentación interactiva de la API

Rutas:
    POST /estimar    los 6 datos del inmueble → estimado, rango (90 %), explicación y avisos (422 si no hay ventas cerca)
    POST /curva      el estimado para varias áreas en el mismo lugar («¿y si fuera más grande?»)
    GET  /zona       área típica y número de ventas de un tipo cerca de un punto (para proponer el área en la página)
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
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from precio_vivienda import config as C                         # noqa: E402
from precio_vivienda.prediccion import Estimador                # noqa: E402

CARO = 1_500_000_000                                             # por encima, el error mediano sube a ~24 %
POCAS_PARECIDAS = 20                                             # menos ventas parecidas cerca: se avisa
MIN_VENTAS_CERCA = 1                                             # con menos ventas del mismo tipo a 1,5 km no se da precio
POCAS_VENTAS_CERCA = 10                                          # con menos, se avisa que el error típico sube a ~25 %
# (experimento 12: sin ninguna venta del mismo tipo cerca el error mediano se duplica, 32 % contra 15 %; con 1 a 9, ~25 %)
POCAS_COMBINACION = 30                                           # menos ventas en el país con ese tipo, área y baños: se avisa
PLURAL = {"Apartamento": "apartamentos", "Casa": "casas", "Oficina": "oficinas", "Local comercial": "locales"}
EJEMPLO = {"tipo": "Apartamento", "ciudad": "Bogotá D.C", "lat": 4.676, "lon": -74.048, "area_m2": 80, "banos": 2}
LIMITES = ["Aprendió con precios de oferta (lo que pedía el vendedor) de anuncios de marzo de 2019 a marzo de 2020, no con "
           "precios de cierre. El precio de hoy es un ajuste general con un índice nacional.",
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
              docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None,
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


class OtroTipo(BaseModel):
    tipo: str
    ventas: int
    area_tipica: float | None = None
    precio_m2_tipico: float | None = None


class Zona(BaseModel):
    radio_km: float
    ventas_tipo: int = Field(description="Ventas de ese tipo a menos de radio_km (en los datos de entrenamiento)")
    parecidas: int | None = Field(default=None, description="De ellas, cuántas tienen un área parecida (±30 %)")
    area_parecida: list[int] | None = Field(default=None, description="El área que se considera parecida: [mínima, máxima]")
    area_tipica: float | None = Field(default=None, description="Área mediana de ese tipo cerca (si hay 5 o más ventas)")
    precio_m2_tipico: float | None = Field(default=None, description="Precio por m² mediano de ese tipo cerca (si hay 5 o más)")
    otros: list[OtroTipo] = Field(default=[], description="Lo mismo para los otros tipos de inmueble")


class Ajuste(BaseModel):
    factor: float = Field(description="Multiplicador para llevar los precios del modelo a la fecha del índice")
    variacion_pct: float = Field(description="Cuánto subieron los precios de la vivienda usada desde los anuncios, en %")
    variacion_real_pct: float = Field(description="Lo mismo descontando la inflación, en %")
    fecha_indice: str
    fecha_indice_texto: str
    periodo_datos: str = Field(description="Cuándo se publicaron los anuncios con que aprendió el modelo")
    fuente: str


class PrecioHoy(BaseModel):
    estimado: int
    bajo: int
    alto: int


class Combinacion(BaseModel):
    ventas_pais: int = Field(description="Ventas del mismo tipo, área parecida (±30 %) y los mismos baños en todo el país")
    ventas_cerca: int = Field(description="Lo mismo a menos de 1,5 km")
    maximo_comun: int | None = Field(default=None, description="Máximo de baños común para ese tipo y esa área")


class Estimacion(BaseModel):
    estimado: int = Field(description="Precio estimado en pesos colombianos")
    rango: Rango
    explicacion: Explicacion | None = Field(default=None, description="De la regla simple al modelo")
    zona: Zona | None = Field(default=None, description="Cuántas ventas parecidas respaldan la estimación cerca")
    hoy: PrecioHoy | None = Field(default=None, description="El estimado y su rango llevados a la fecha del índice (ajuste general)")
    combinacion: Combinacion | None = Field(default=None, description="Qué tan común es este tipo con esta área y estos baños")
    ajuste: Ajuste | None = Field(default=None, description="Cómo se llevó a precios de hoy")
    avisos: list[str] = Field(description="Por qué esta estimación puede ser menos segura (vacío si no hay nada que advertir)")


@app.exception_handler(RequestValidationError)
async def datos_invalidos(_request: Request, error: RequestValidationError):
    """Los errores de formato (falta un campo, un texto donde va un número) también en español."""
    campos = ", ".join(str(e["loc"][-1]) for e in error.errors())
    return JSONResponse(status_code=422, content={"detail": f"Datos inválidos o faltantes en: {campos}"})


def exigir_ventas_cerca(inmueble):
    """Lo que hay en la zona, o un error 422 si no hay ninguna venta del mismo tipo a menos de 1,5 km: ahí el modelo no tiene
    con qué comparar, copia otra zona (otro municipio, a veces) y se equivoca el doble, así que no se da precio."""
    if inmueble.tipo not in PLURAL:
        return None                                              # la validación normal se encarga del tipo inválido
    z = estado["estimador"].vecindario(inmueble.lat, inmueble.lon, inmueble.tipo, inmueble.area_m2)
    if z is not None and z["ventas_tipo"] < MIN_VENTAS_CERCA:
        raise HTTPException(status_code=422, detail={
            "codigo": "sin_ventas_cerca",
            "mensaje": f"No hay ventas de {PLURAL[inmueble.tipo]} a menos de {str(z['radio_km']).replace('.', ',')} km en los datos: aquí el "
                       f"modelo no tiene con qué comparar y se equivoca el doble de lo normal, así que no da un precio. "
                       f"Pruebe otro punto o otro tipo de inmueble."})
    return z


# ---------------------------------------------------------------------------------------------- rutas
@app.post("/api/estimar", response_model=Estimacion, summary="Estimar el precio de un inmueble")
def estimar(inmueble: Inmueble):
    entrada = {"property_type": inmueble.tipo, "l3": inmueble.ciudad, "lat": inmueble.lat, "lon": inmueble.lon,
               "surface_total": inmueble.area_m2, "bathrooms": inmueble.banos}
    try:
        r = estado["estimador"].estimar(entrada)[0]                # primero se validan los datos (tipo, área, Colombia)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    zona = exigir_ventas_cerca(inmueble)
    avisos = []
    if r["estimado"] > CARO:
        avisos.append("En inmuebles de más de 1.500 millones el modelo se equivoca más (error mediano ~24 %).")
    if inmueble.ciudad not in {c["ciudad"] for c in estado["ciudades"]}:
        avisos.append(f"Hay pocas ventas de «{inmueble.ciudad}» en los datos: la estimación se apoya sobre todo en las coordenadas.")
    if zona and zona["ventas_tipo"] < POCAS_VENTAS_CERCA:
        n = zona["ventas_tipo"]
        avisos.append(f"Cerca hay {'una sola venta' if n == 1 else f'solo {n} ventas'} de {PLURAL[inmueble.tipo]} en los datos: "
                      f"en zonas así, la mitad de las estimaciones se equivoca más de un 25 %.")
    elif zona and zona["parecidas"] is not None and zona["parecidas"] < POCAS_PARECIDAS:
        cuantas = "no hay" if zona["parecidas"] == 0 else f"hay solo {zona['parecidas']}"
        avisos.append(f"A menos de {str(zona['radio_km']).replace('.', ',')} km {cuantas} {PLURAL[inmueble.tipo]} de un tamaño parecido en los datos: "
                      f"la estimación se apoya en {PLURAL[inmueble.tipo]} de otras zonas y puede desviarse.")
    combinacion = estado["estimador"].combinacion(inmueble.lat, inmueble.lon, inmueble.tipo, inmueble.area_m2, inmueble.banos)
    if combinacion and (combinacion["ventas_pais"] < POCAS_COMBINACION
                        or (combinacion["maximo_comun"] is not None and inmueble.banos > combinacion["maximo_comun"])):
        miles = lambda n: f"{n:,.0f}".replace(",", ".")                     # 1.000 y no 1,000
        avisos.append(f"En los datos casi no hay {PLURAL[inmueble.tipo]} de unos {miles(inmueble.area_m2)} m² con {inmueble.banos:g} baños "
                      f"({miles(combinacion['ventas_pais'])} en el país, {miles(combinacion['ventas_cerca'])} cerca): "
                      f"esta estimación es poco confiable.")
    if inmueble.banos is None:
        avisos.append("Sin el número de baños se usa el valor típico: la estimación es un poco menos precisa.")
    cobertura = estado["estimador"].rango.get("cobertura_en_prueba", 0.9)
    e = estado["estimador"].explicar(entrada, r["estimado"])
    explicacion = Explicacion(**{**e, "precio_m2_referencia": round(e["precio_m2_referencia"]), "precio_referencia": round(e["precio_referencia"]),
                                 "ajuste_modelo_pct": round(e["ajuste_modelo_pct"], 1)}) if e else None
    a = estado["estimador"].ajuste
    hoy = PrecioHoy(estimado=round(r["estimado"] * a["factor"]), bajo=round(r["bajo"] * a["factor"]), alto=round(r["alto"] * a["factor"])) if a else None
    return Estimacion(estimado=round(r["estimado"]), avisos=avisos, explicacion=explicacion, zona=Zona(**zona) if zona else None,
                      hoy=hoy, ajuste=Ajuste(**a) if a else None, combinacion=Combinacion(**combinacion) if combinacion else None,
                      rango=Rango(bajo=round(r["bajo"]), alto=round(r["alto"]), confianza=round(cobertura, 3)))


class PuntoCurva(BaseModel):
    area_m2: float
    estimado: int
    bajo: int
    alto: int


@app.post("/api/curva", response_model=list[PuntoCurva], summary="El estimado para varias áreas en el mismo lugar")
def curva(inmueble: Inmueble):
    """Con los demás datos iguales (tipo, ubicación y baños), el precio para áreas de un tercio a tres veces la del inmueble
    (dentro de 15–1.000 m²). Muestra que el precio no crece en línea recta con los m²."""
    entrada = {"property_type": inmueble.tipo, "l3": inmueble.ciudad, "lat": inmueble.lat, "lon": inmueble.lon,
               "surface_total": inmueble.area_m2, "bathrooms": inmueble.banos}
    try:
        puntos = estado["estimador"].curva(entrada)                # primero se validan los datos
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    exigir_ventas_cerca(inmueble)
    return [PuntoCurva(area_m2=p["area_m2"], estimado=round(p["estimado"]), bajo=round(p["bajo"]), alto=round(p["alto"])) for p in puntos]


@app.get("/api/zona", response_model=Zona | None, summary="Ventas de un tipo cerca de un punto y su área típica")
def zona(lat: float, lon: float, tipo: str):
    """Para proponer el área en la página: si hay 5 o más ventas de ese tipo a menos de 1,5 km, su área mediana."""
    if tipo not in C.TIPOS:
        raise HTTPException(status_code=422, detail=f"Tipo de inmueble no válido: use uno de estos: {', '.join(C.TIPOS)}")
    z = estado["estimador"].vecindario(lat, lon, tipo)
    return Zona(**z) if z else None


@app.get("/api/opciones", summary="Tipos de inmueble, ciudades y área permitida")
def opciones():
    return {"tipos": C.TIPOS, "ciudades": estado["ciudades"], "area_m2": {"minima": C.M2_MIN, "maxima": C.M2_MAX},
            "banos_comunes": {t: [{"desde": f["desde"], "hasta": f["hasta"], "maximo": f["maximo"]} for f in filas]
                              for t, filas in (estado["estimador"].banos_comunes or {}).items()}}


@app.get("/api/modelo", summary="Qué tan confiable es el modelo")
def modelo():
    f = estado["estimador"].ficha
    p = f["prueba"]
    return {"modelo": f.get("modelo"), "datos": f.get("datos"),
            "prueba": {"error_pct_mediano": round(p["error_pct_mediano"], 1), "dentro_20_pct": round(p["dentro_20"] * 100, 1),
                       "error_medio_millones": round(p["mae"] / 1e6, 1), "r2": round(p["r2"], 3)},
            "comparacion": [{"metodo": nombre, "error_pct_mediano": round(m["error_pct_mediano"], 1),
                             "dentro_20_pct": round(m["dentro_20"] * 100, 1)} for nombre, m in f["comparacion_prueba"].items()],
            "error_por_rango_de_precio": f.get("por_rango_pct_mediano"), "cobertura_rango": f.get("cobertura_rango"),
            "ajuste": estado["estimador"].ajuste,
            "importancia": [{"variable": i["variable"], "aumento_error_pct_mediano": round(i["aumento_error_pct_mediano"], 1),
                             "aumento_error_medio_millones": round(i["aumento_error_medio"] / 1e6, 1)} for i in f.get("importancia") or []],
            "embudo": f.get("embudo"),
            "limites": LIMITES}


@app.get("/api/salud", summary="Estado del servicio")
def salud():
    return {"estado": "ok", "modelo_cargado": "estimador" in estado}


# La página web (web/) en la raíz. Va al final: las rutas de la API, definidas antes, tienen prioridad.
class PaginasSinCacheVieja(StaticFiles):
    """La web son pocos archivos pequeños: que el navegador pregunte siempre si cambiaron (ETag) y nunca muestre un CSS viejo."""

    def file_response(self, *args, **kwargs):
        r = super().file_response(*args, **kwargs)
        r.headers["Cache-Control"] = "no-cache"
        return r


app.mount("/", PaginasSinCacheVieja(directory=Path(__file__).resolve().parents[1] / "web", html=True), name="web")
