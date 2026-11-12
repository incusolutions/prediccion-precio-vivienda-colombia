# Precio de vivienda en Colombia

**¿Cuánto vale un inmueble?** Con el área, la ubicación, el número de baños y el tipo (apartamento, casa, oficina o
local), este proyecto estima el precio de venta en cualquier ciudad de Colombia y dice **qué tan segura es la
estimación**, con un rango que contiene el precio real 9 de cada 10 veces.

Entrenado con 128.634 ventas publicadas en Properati entre marzo de 2019 y marzo de 2020, y llevado a precios de hoy
con el índice de precios de la vivienda usada del Banco de la República.

## Resultado: ¿le gana a lo que haría cualquiera?

Antes de entrenar un modelo hay que medir la alternativa simple. En las mismas 32.159 ventas de prueba, que el modelo
nunca vio:

| Cómo se estima el precio | Error mediano | Aciertos dentro del 20 % | Error medio |
|---|---:|---:|---:|
| Siempre el precio promedio | 72,0 % | 13,6 % | 370 millones |
| Precio por m² típico de la ciudad y el tipo × m² | 23,6 % | 43,2 % | 184 millones |
| Precio por m² típico de la zona (~1 km) y el tipo × m² | 19,1 % | 52,0 % | 158 millones |
| **Este modelo** | **15,7 %** | **59,7 %** | **129 millones** |

La regla por zona ya es buena; el modelo baja el error mediano **casi una cuarta parte**, porque combina la ubicación
exacta, el área, los baños y el tipo, y aprende cómo se combinan en vez de aplicar un solo precio por m².

## Un ejemplo

| Inmueble | Modelo (2019–2020) | Rango (90 %) | Hoy (ajuste) |
|---|---:|---:|---:|
| Apartamento de 80 m² y 2 baños, norte de Bogotá | 537 millones | 318 a 890 millones | 840 millones |
| El mismo apartamento, sur de Bogotá | 216 millones | 140 a 333 millones | 338 millones |
| Casa de 200 m² y 3 baños, El Poblado (Medellín) | 617 millones | 366 a 1.023 millones | 966 millones |

El modelo da precios de oferta de 2019–2020; la última columna los lleva a junio de 2026 con el IPVU (×1,5657).

## Precio de hoy

El modelo aprendió con precios de oferta de **marzo de 2019 a marzo de 2020**. Para mostrar un precio de hoy se usa el
**índice de precios de la vivienda usada (IPVU) del Banco de la República** ([`referencias/`](referencias/)): entre los
trimestres de los anuncios (promediados según cuántos se publicaron en cada uno) y junio de 2026 subió **56,6 %**.
Descontando la inflación subió apenas **1,4 %**: casi todo es inflación. Es un ajuste general, igual para todo el país;
la página permite ver el precio de hoy o el del modelo.

## Cómo funciona

### 1. Datos y limpieza

Anuncios de [Properati Data](https://www.properati.com.co) publicados en Kaggle. Cada filtro se decidió mirando los datos
([notebook de exploración](notebooks/exploracion.ipynb)) y se aplica con [`limpieza.py`](src/precio_vivienda/limpieza.py):

| Paso | Ventas que quedan |
|---|---:|
| Anuncios originales | 970.068 |
| Ventas en pesos, con precio, m², ciudad y tipo útil (apartamento, casa, oficina, local) | 187.580 |
| Área entre 15 y 1.000 m² y precio entre 20 y 10.000 millones | 181.032 |
| Sin anuncios repetidos (mismas coordenadas, precio y área) | 155.415 |
| Con coordenadas | **128.634** |

Algunas decisiones: el tipo «Otro» se descartó porque una muestra mostró que era un cajón mal clasificado; lotes y fincas
se miden por terreno y no encajan; las «casas» de más de 1.000 m² casi siempre informaban el área del lote.

### 2. Entradas

El modelo pide **6 datos**: tipo de inmueble, ciudad, latitud y longitud, área y baños. Se probó con barrio y número de
habitaciones: faltaban en hasta el 61 % de los anuncios y casi no aportaban, así que la app es más simple sin ellos.

### Qué pesa más

Desordenando un dato a la vez en las ventas de prueba y midiendo cuánto sube el error mediano:

| Área | Ubicación exacta | Baños | Ciudad | Tipo |
|---:|---:|---:|---:|---:|
| +29,2 puntos | +15,9 | +5,6 | +4,3 | +2,9 |

### 3. Modelo

El **promedio de un bosque aleatorio (50 árboles, 30 %) y un boosting con reglas de coherencia (70 %)**, cada uno
dentro de un `Pipeline` de scikit-learn: variables derivadas (coordenadas rotadas,
m² por baño), imputación, escalado y codificación de la ciudad, todo aprendido solo con los datos de entrenamiento.
Aprende el **logaritmo del precio**: los precios van de 20 millones a 10.000 millones, y así el modelo minimiza errores en
porcentaje y no descuida los inmuebles baratos.

### 4. Rango de predicción

A partir de cuánto se equivocó el modelo en validación cruzada (sin tocar la prueba) se calcula, para cada rango de
precio, entre qué proporción del estimado suele caer el precio real. En la prueba, el rango contiene el precio real el
**90,4 %** de las veces.

## Precisión por rango de precio

| Precio real | menos de 150 M | 150–250 M | 250–400 M | 400–700 M | 700–1.500 M | más de 1.500 M |
|---|---:|---:|---:|---:|---:|---:|
| Error mediano | 17,3 % | 13,7 % | 14,1 % | 15,5 % | 19,0 % | 23,5 % |

## Decisiones y experimentos

Todo lo que se probó, con sus números, está en [`experimentos/RESULTADOS.md`](experimentos/RESULTADOS.md). En resumen:

- **El logaritmo del precio** ayuda poco en general, pero mejora a los inmuebles baratos, que son la mayoría.
- **El bosque aleatorio le ganó al boosting**, incluso afinado; las variables derivadas mejoraron un 2 %.
- **La mejora del afinado es real**: se repitió en 5 repartos distintos y mejoró en los 5.
- **Quitar los inmuebles caros no ayuda** a los demás, así que no se quitó nada.
- **Un modelo publicable**: el más preciso pesaba 1,2 GB; un bosque de 50 árboles pesa **39 MB** y pierde 0,35 puntos.
- **Coherente con los baños y el área**: probando la página en Bucaramanga, más baños a veces bajaba el precio. Medido,
  pasaba en 9 de cada 100 casos (y con 10 m² más, en 12). El modelo final **promedia el bosque (30 %) con un boosting
  que obedece la regla «más área y más baños nunca bajan el precio» (70 %)**: las incoherencias bajan a 1 de cada
  1.000, a cambio de ~0,7 puntos de error. Además, la página no deja elegir más baños de los que son comunes para el
  área (un apartamento de 53 m² con 3 baños casi no existe en los datos y ahí el modelo adivinaba).

## Límites

- Son **precios de oferta** de marzo de 2019 a marzo de 2020: lo que pedía el vendedor, no el de cierre. El precio de
  hoy es un ajuste nacional con el IPVU: cada ciudad y cada zona cambió distinto.
- El modelo no sabe el estrato, el estado, el piso ni los acabados: ahí está la mayor parte del error que queda.
- Los inmuebles de **más de 1.500 millones** se estiman peor (24 % de error mediano): son pocos y muy distintos entre sí.
- Una sola fuente de datos: no se ha comparado con otras.

## API

Una API con FastAPI que carga el modelo una vez y responde en milisegundos:

```bash
.venv/bin/uvicorn api.main:app --reload       # documentación interactiva en http://127.0.0.1:8000/api/docs
```

| Ruta | Qué hace |
|---|---|
| `POST /api/estimar` | Los 6 datos del inmueble → estimado, rango (90 %), **explicación** y avisos cuando la estimación es menos segura. Si no hay ninguna venta del mismo tipo a menos de 1,5 km, responde 422 (`sin_ventas_cerca`): ahí el error se duplica (experimento 12) |
| `POST /api/curva` | El estimado para áreas de un tercio a tres veces la del inmueble, en el mismo lugar: «¿y si fuera más grande?» |
| `GET /api/zona` | Lo que hay a menos de 1,5 km: ventas de cada tipo, área y precio por m² típicos (la página propone el área con esto) |
| `GET /api/opciones` | Tipos de inmueble, las 64 ciudades con suficientes ventas (con su centro, para el mapa) y el área permitida |
| `GET /api/modelo` | Qué tan confiable es: error, comparación con las reglas simples, precisión por rango de precio y límites |
| `GET /api/salud` | Si el servicio está vivo y el modelo cargado |

```bash
curl -X POST http://127.0.0.1:8000/api/estimar -H "Content-Type: application/json" \
     -d '{"tipo": "Apartamento", "ciudad": "Bogotá D.C", "lat": 4.676, "lon": -74.048, "area_m2": 80, "banos": 2}'
```
```json
{"estimado": 536775456,
 "rango": {"bajo": 318146813, "alto": 889920028, "confianza": 0.904},
 "explicacion": {"precio_m2_referencia": 6812232, "nivel": "zona", "referencia_de": "la zona (~1 km)",
                 "ventas_referencia": 362, "precio_referencia": 544978582, "ajuste_modelo_pct": -1.5},
 "avisos": []}
```

**La explicación** parte de la regla simple (precio por m² típico de la zona y el tipo, con 362 ventas detrás) y dice
cuánto la corrige el modelo. En el sur de Bogotá, por ejemplo, la zona no tiene ventas suficientes y la regla usa el
promedio de toda la ciudad: el modelo, que ve la ubicación exacta, la corrige un 48 % hacia abajo.

Los datos inválidos (un tipo que no existe, un área fuera de 15–1.000 m², coordenadas fuera de Colombia) se rechazan
con un mensaje en español. Y cuando a menos de 1,5 km hay menos de 20 ventas parecidas (mismo tipo, área ±30 %), la
respuesta lo **avisa**: la estimación se apoya en otras zonas y puede desviarse (ver el experimento 10 de
[`RESULTADOS.md`](experimentos/RESULTADOS.md), que nació de probar la página con una casa en Bucaramanga).

## Página web

La misma API sirve dos páginas (carpeta [`web/`](web/)):

- `/` — **la página del proyecto**: qué es, el resultado frente a las reglas simples, cómo se hizo, qué pesa más en el
  precio, tres casos reales de Bucaramanga que cambiaron el modelo, la precisión por rango de precio y los límites. Las
  cifras se leen de `GET /api/modelo`: no hay números del modelo escritos a mano.
- `/app/` — **la app** para estimar un precio:


- Arranca mostrando el **precio de hoy**; un interruptor cambia al precio del modelo (2019–2020), y con él cambian
  todos los valores en pesos de la página.
- Se marca el inmueble en el **mapa** (OpenStreetMap) y se eligen tipo, área y baños. Al cambiar el tipo, el área se
  ajusta sola a la típica de ese tipo en la zona (una casa no mide lo mismo que un apartamento).
- El resultado muestra el precio y su **rango dibujado como una cota de plano**, con una marca de dónde quedaría la regla
  simple de la zona: se ve cuánto la corrige el modelo.
- **«Lo que hay en la zona»**: cuántas ventas de ese tipo hay a menos de 1,5 km, su área y precio por m² típicos,
  cuántas tienen un tamaño parecido (si son pocas, lo dice) y lo mismo de los otros tipos.
- **«Cómo se llegó a este precio»** cuenta en dos pasos la explicación de la API.
- **«¿Y si fuera más grande o más pequeño?»**: al mover el área se recalcula al instante, y una curva muestra el precio
  para otras áreas en el mismo lugar. Sale en escalones, porque los árboles aprenden por tramos, y así se muestra.

HTML, CSS y JavaScript sin frameworks; la tipografía es Archivo (Google Fonts) y el mapa usa Leaflet.

Todas las direcciones son relativas, así que el proyecto funciona igual en la raíz o bajo un prefijo detrás de un proxy
(por ejemplo `/vivienda/`): basta arrancar con `uvicorn api.main:app --root-path /vivienda` para que la documentación
de la API apunte bien.

## Próximamente

- Imagen de Docker.
- Publicarla en internet.

## Cómo correrlo

Requiere Python 3.13.

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt

.venv/bin/python scripts/bajar_datos.py    # ~540 MB de Kaggle; necesita un token (ver datos/README.md)
.venv/bin/python scripts/limpiar.py        # 970.068 anuncios → 128.634 ventas
.venv/bin/python scripts/entrenar.py       # entrena, mide y guarda modelos/precio_vivienda/ (~1 minuto)
.venv/bin/python -m pytest                 # 51 pruebas
```

Para estimar desde Python:

```python
from precio_vivienda.prediccion import Estimador

Estimador().estimar({"property_type": "Apartamento", "l3": "Bogotá D.C", "lat": 4.676, "lon": -74.048,
                     "surface_total": 80, "bathrooms": 2})
# [{'estimado': 536775456.0, 'bajo': 318146813.0, 'alto': 889920028.0}]   (en pesos, 2019-2020)
```

## Versiones del modelo

Cada vez que se entrena, el modelo queda en `modelos/precio_vivienda/` (el que usa la API) y una copia en
`modelos/versiones/<commit>/`, con el commit de git del código que lo produjo (y `-cambios` si había código sin
commit). Así se puede comparar o volver a una versión anterior sin reentrenar. Para servir una versión vieja al lado de la
actual:

```bash
MODELO_DIR=modelos/versiones/6e7d453 .venv/bin/uvicorn api.main:app --port 8001
```

Los modelos no se suben a git (pesan ~40 MB cada uno); con el código de un commit y los mismos datos, el entrenamiento
da exactamente el mismo modelo.

## Estructura

```
src/precio_vivienda/
  config.py        decisiones del proyecto (filtros, entradas, modelo)
  limpieza.py      de los anuncios originales a las ventas útiles
  variables.py     variables derivadas (no usan el precio)
  modelo.py        el pipeline completo
  zonas.py         precio por m² de referencia por zona (la regla simple y la explicación)
  evaluacion.py    reparto, métricas, reglas simples y rango de predicción
  prediccion.py    estimador con validación de la entrada
  ajuste.py        precio de hoy con el índice de vivienda usada
api/               la API con FastAPI
web/               la página del proyecto; web/app/ la app (HTML, CSS y JavaScript)
scripts/           bajar datos, limpiar y entrenar
experimentos/      resultados de todo lo probado y comparación de modelos
referencias/       el índice de precios de vivienda usada del Banco de la República
notebooks/         exploración de los datos
tests/             pruebas con datos inventados (fuga de datos, filtros, rango, entradas inválidas)
```

## Datos y créditos

Datos de **[Properati Data](https://www.properati.com.co)**, publicados en Kaggle como
[Property Listings for 5 South American Countries](https://www.kaggle.com/datasets/rmjacobsen/property-listings-for-5-south-american-countries).
Gracias a Properati por publicar sus datos para uso libre. Los datos no se incluyen en este repositorio: se bajan con
`scripts/bajar_datos.py`.
