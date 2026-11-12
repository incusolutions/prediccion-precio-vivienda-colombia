"""Las decisiones del proyecto en un solo lugar: rutas, filtros de limpieza, entradas y modelo."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
DATOS = RAIZ / "datos"
ORIGINAL = DATOS / "co_properties.csv"               # anuncios de Colombia de Properati (Kaggle), sin modificar
LIMPIOS = DATOS / "ventas_limpias.csv"
MODELO = RAIZ / "modelos" / "precio_vivienda"
IPVU = RAIZ / "referencias" / "ipvu_banrep.csv"                 # índice de precios de vivienda usada (Banco de la República)

DATASET_KAGGLE = "rmjacobsen/property-listings-for-5-south-american-countries"
SEMILLA = 42

# ---------------------------------------------------------------------------------------------- limpieza
# Cada filtro se decidió mirando los datos (ver notebooks/exploracion.ipynb y el README).
TIPOS = ["Apartamento", "Casa", "Oficina", "Local comercial"]   # «Otro» es un cajón mal clasificado; lotes y fincas se miden por terreno
M2_MIN, M2_MAX = 15, 1_000                                       # menos de 15: errores; más de 1.000: casi todo casas que miden el lote
PRECIO_MIN, PRECIO_MAX = 20_000_000, 10_000_000_000              # pesos
CLAVE_REPETIDOS = ["lat", "lon", "price", "surface_total"]       # mismo lugar, precio y área = el mismo inmueble anunciado otra vez
COLUMNAS_LIMPIAS = ["property_type", "l3", "l4", "lat", "lon", "surface_total", "rooms", "bedrooms", "bathrooms", "price",
                    "start_date"]                                 # fecha de publicación: no la usa el modelo, sí el ajuste a hoy

# ---------------------------------------------------------------------------------------------- modelo
OBJETIVO = "price"
# Barrio y habitaciones se dejan fuera: faltan en 61 % y 33-47 % de los anuncios y casi no aportan (importancia ~2 %).
EXCLUIR = ["l4", "rooms", "bedrooms"]
PRUEBA = 0.25                                                    # se aparta al inicio y se usa una sola vez
PLIEGUES = 5
MIN_FRECUENCIA = 50                                              # ciudades con menos anuncios se agrupan en «otras»
ARBOLES, HOJA = 50, 3                                            # el modelo liviano (41 MB): ver experimentos/RESULTADOS.md
PESO_BOSQUE = 0.3                                                # modelo final: 30 % bosque + 70 % boosting con reglas (experimento 11)

# ---------------------------------------------------------------------------------------------- baños según el área
# Un número de baños es «común» para un tipo y un rango de área si tiene al menos el 2 % y 20 de esas ventas.
# Más que eso casi no aparece en los datos: la página no lo permite y la API avisa.
BORDES_AREA = [15, 40, 60, 80, 100, 130, 170, 250, 400, 1000]
BANOS_MIN_PCT, BANOS_MIN_VENTAS = 0.02, 20
