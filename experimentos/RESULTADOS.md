# Qué se probó y qué se decidió

Todos los números son de las mismas 128.634 ventas, con la misma prueba (25 %, semilla 42). Las decisiones se tomaron con
**validación cruzada sobre el entrenamiento**; la prueba se usó para reportar. Una advertencia honesta: la prueba se miró
en varias de las corridas iniciales (v1–v5), así que la cifra final no es del todo «virgen»; por eso se verificó también
con 5 repartos distintos (ver *Ruido*).

Los experimentos 1–7 se corrieron con la plantilla de entrenamiento de un curso propio, antes de crear este repositorio;
el código del modelo final aquí reproduce **exactamente** su resultado (mismo error hasta el último peso).
`comparar_modelos.py` repite el experimento 8 con este paquete.

## 0. Reglas simples: ¿vale la pena un modelo?

Antes de cualquier modelo, lo que haría cualquiera en una hoja de cálculo. En la prueba:

| Cómo se estima | Error mediano | Dentro del 20 % | Error medio |
|---|---|---|---|
| Siempre el precio promedio | 72,0 % | 13,6 % | 369,7 M |
| Precio por m² de la ciudad y el tipo × m² | 23,6 % | 43,2 % | 184,1 M |
| Precio por m² de la zona (~1 km) y el tipo × m² | 19,1 % | 52,0 % | 157,5 M |
| **Modelo final** | **14,9 %** | **61,1 %** | **127,0 M** |

El promedio por zona ya es una buena regla; el modelo baja el error mediano casi una cuarta parte.

## 1. Primer modelo y el logaritmo del precio

El precio va de 20 millones a 10.000 millones, con cola larga: entrenar con el logaritmo hace que el modelo minimice
errores en **porcentaje** y no en pesos.

| | Sin logaritmo | Con logaritmo |
|---|---|---|
| Error mediano | 15,1 % | **14,9 %** |
| Error medio en % | 26,4 % | **23,7 %** |
| Inmuebles de menos de 150 M | 18,3 % | **16,4 %** |
| Inmuebles de más de 1.500 M | **21,6 %** | 24,9 % |

Ayuda poco en general, mejora a los baratos (la mayoría) y empeora a los muy caros (5 % de los casos). **Se dejó.**

## 2. Ciudades raras agrupadas

Hay 242 ciudades; agrupar las de menos de 50 ventas no cambió el error (14,9 %), pero simplifica el modelo. **Se dejó.**

## 3. Qué variables pesan (importancia por permutación, en millones de error)

| m² | ciudad | longitud | latitud | baños | tipo | habitaciones | barrio | ambientes |
|---|---|---|---|---|---|---|---|---|
| 215 | 60 | 58 | 43 | 32 | 30 | 4,5 | 4,1 | 3,1 |

## 4. Sin barrio ni habitaciones

Faltan en 61 % (barrio) y 33–47 % (habitaciones) de los anuncios. Quitarlos subió el error mediano de 14,9 % a 15,1 %
(dentro del ruido). **Se quitaron**: la app pide 6 datos (tipo, ciudad, ubicación, m² y baños) en vez de 9.

## 5. Hiperparámetros y variables derivadas (validación cruzada, error medio)

| Modelo | Error medio |
|---|---|
| **Bosque, hoja 1, con variables derivadas** | **127,0 M** |
| Bosque, hoja 3, 50 % de las variables por corte, con derivadas | 127,4 M |
| Bosque, hoja 1 | 129,3 M |
| Bosque, hoja 3 (el de antes) | 130,2 M |
| Bosque, hoja 5 | 131,9 M |
| Boosting (tasa 0,05, 63 hojas, 600 rondas) | 132,1 M |
| Extra-árboles | 132,9 M |
| Boosting por defecto | 140,4 M |

Variables derivadas: coordenadas rotadas 45° (latitud ± longitud), m² por baño y logaritmo de los m². El bosque le ganó
al boosting incluso afinado. Resultado en la prueba (v6): error mediano 14,5 %, R² 0,746.

## 6. Ruido: ¿la mejora es real?

El modelo afinado contra el de antes, en 5 repartos distintos: mejoró en **5 de 5**, entre 2,7 y 3,5 millones de error
medio (unos 0,6 puntos de error mediano). La mejora es real, pero pequeña (~2,5 %).

## 7. ¿Quitar lo que falla?

Los inmuebles de más de 1.500 millones fallan más (~24 %). Evaluado en las mismas 30.605 filas de apartamentos y casas
por debajo de 3.108 M:

| Entrenado con | Error mediano |
|---|---|
| Todo | 14,2 % |
| Sin el 1 % más caro | 14,2 % |
| Solo apartamentos y casas | 14,3 % |
| Las dos cosas | 14,2 % |

**No se quitó nada**: no mejora y la app prometería menos.

## 8. Un modelo que se pueda publicar (`comparar_modelos.py`)

El mejor modelo (v6) pesaba 1,2 GB. Validación cruzada del entrenamiento:

| Modelo | Error mediano | Peso | Comprimido | Carga |
|---|---|---|---|---|
| Bosque 150 árboles, hoja 1 (v6) | 14,90 % | 1.199 MB | 282 MB | 3,5 s |
| **Bosque 50 árboles, hoja 3** | **15,25 %** | 121 MB | **39 MB** | 0,4 s |
| Bosque 150 árboles, hoja 5 | 15,51 % | 211 MB | 70 MB | 1,0 s |
| Bosque 150 árboles, hoja 10 | 16,12 % | 103 MB | 35 MB | 0,3 s |
| Boosting 127 hojas | 16,15 % | 7 MB | 3 MB | 0,05 s |
| Boosting 63 hojas | 16,42 % | 4 MB | 2 MB | 0,06 s |

**Elegido: bosque de 50 árboles, hoja 3** — 30 veces más liviano por 0,35 puntos de error. En la prueba: error mediano
14,9 % (v6: 14,5 %).

## 9. Rango de predicción

Cuantiles 5 % y 95 % de (precio real ÷ estimado), por rango de la estimación, calculados con validación cruzada del
entrenamiento. En la prueba el rango contiene el precio real el **90,3 %** de las veces (89,8–91,3 % en cada rango de
precio). Es ancho (el alto es ~2,5 veces el bajo): es lo que de verdad sabe el modelo sin datos de acabados, piso o
estrato.

## 10. ¿Y si el modelo recibe el precio por m² de la zona? (`referencia_zona.py`)

Al probar la página en Bucaramanga, una casa de 80 m² salía 32 % más barata que un apartamento igual, cuando las ventas
de la zona sugieren un 10–20 %. Cerca hay solo 17 casas de ese tamaño, y el modelo completa con casas pequeñas de otras
ciudades (en el país valen 31 % menos por m² que los apartamentos). Se probó darle al modelo el precio por m² típico de
la zona y el tipo como variable, calculado sin fuga (cada venta lo recibe calculado con las demás). Validación cruzada:

| | Modelo actual | Con la referencia de zona |
|---|---|---|
| Error mediano, todo | **15,25 %** | 16,18 % |
| Apartamentos | **12,65 %** | 13,42 % |
| Casas | **19,01 %** | 20,00 % |
| Casas de 60–100 m² en Bucaramanga (136) | **17,5 %** | 19,5 % |
| El caso de Cabecera: casa vs. apartamento | −32 % | −11 % |

El ejemplo que motivó la prueba se ve mejor, pero **el modelo empeora en casi todo**, incluidas las casas pequeñas de
Bucaramanga: el precio por m² de una zona con pocas ventas es ruidoso y el modelo le cree más que a las coordenadas.
**No se adoptó.** En su lugar, la API **avisa** cuando hay menos de 20 ventas parecidas (mismo tipo, ±30 % de área) a
menos de 1,5 km, y la página propone el área típica de cada tipo en la zona.

## 11. ¿Responde con sentido a los baños y al área? (`coherencia_banos.py`)

Probando la página en Bucaramanga (El Prado), un apartamento de 94 m² valía menos con 3 baños que con 2, aunque en los
datos de la zona y del país más baños es más caro (cerca: 290 M con 2 baños, 320 M con 3). Se midió la **coherencia**
en 3.000 ventas de validación: en qué % de los casos agregar un baño, o 10 m², baja el precio más de 5 %.

| Variante | Error mediano | Un baño más baja >5 % | 10 m² más bajan >5 % |
|---|---|---|---|
| Bosque (el de entonces) | **15,25 %** | 9,0 % | 11,6 % |
| Bosque sin «m² por baño» | 15,24 % | 7,1 % | 11,0 % |
| Bosque suave (150 árboles, hoja 10) | 16,12 % | 3,5 % | 4,6 % |
| Boosting con reglas (más área y baños nunca bajan) | 16,80 % | 0 % | 0 % |
| Promedio 50 % bosque + 50 % boosting con reglas | 15,54 % | 0,8 % | 2,0 % |
| **Promedio 30 % bosque + 70 % boosting con reglas** | **15,93 %** | **0,1 %** | **0,4 %** |

**Se adoptó el promedio 30/70**: las incoherencias casi desaparecen a cambio de ~0,7 puntos de error (en la prueba:
15,7 % contra 14,9 %). El 50/50 seguía bajando un 4 % en El Prado; el 30/70 ya no. Las reglas impiden que el precio
**baje**, pero no que **suba demasiado**: un apartamento de 53 m² con 3 baños pasaba de 150 a 210 M, porque casi no
existe en los datos (77 en el país, 1 en Bucaramanga, algunos con errores evidentes). Para esos casos, la página no deja
elegir más baños de los comunes para el área (≥2 % y ≥20 ventas de ese tipo y rango) y la API avisa con cuántas ventas
parecidas cuenta.

## 12. ¿Cuántas ventas cerca hacen falta para dar un precio? (`error_por_ventas_cerca.py`)

Probando la app en Yondó (Antioquia), el modelo daba unos 300 millones de hoy por un apartamento de 80 m². En los 970.068
anuncios no hay ninguno de Yondó, y a menos de 5 km del punto no hay ninguna venta: la más cercana está en Barrancabermeja, al
otro lado del río, y el modelo daba el precio de Barranca. Se midió el error en la prueba según cuántas ventas de
entrenamiento del mismo tipo hay a menos de 1,5 km (lo mismo que ve la app):

| Ventas del mismo tipo a 1,5 km | Error mediano | Dentro del 20 % | Parte de la prueba |
|---|---|---|---|
| 0 | **31,9 %** | 34 % | 0,6 % |
| 1–4 | 25,4 % | 42 % | 1,3 % |
| 5–9 | 25,0 % | 44 % | 1,3 % |
| 10–19 | 20,0 % | 50 % | 2,5 % |
| 20–49 | 20,0 % | 50 % | 5,5 % |
| 50–99 | 17,9 % | 55 % | 8,6 % |
| 100 o más | 15,0 % | 62 % | 80,1 % |

Sin ninguna venta cerca el error se duplica; con la venta más cercana a más de 3 km, el error mediano es de 33–36 %.
**Se adoptó:** sin ninguna venta del mismo tipo a 1,5 km la API no da precio (error 422, `sin_ventas_cerca`) y la app
deshabilita el botón con un mensaje; con 1 a 9, da el precio con un aviso de que el error típico sube a ~25 %.

## Límites

- Precios de **oferta** de 2019–2020, no de cierre ni actuales.
- Sin estrato, estado, piso ni acabados: el techo del error viene de ahí.
- Los inmuebles de más de 1.500 millones se estiman peor (~24 % de error mediano).
