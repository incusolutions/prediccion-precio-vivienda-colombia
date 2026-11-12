# Precio de vivienda en Colombia

Estimación del precio de venta de apartamentos, casas, oficinas y locales en Colombia a partir de su área, ubicación,
número de baños y tipo de inmueble, con un rango que indica qué tan segura es la estimación.

> En construcción. Este README se completará con los resultados, la API y la aplicación web.

## Cómo correrlo

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt

.venv/bin/python scripts/bajar_datos.py    # necesita el token de Kaggle (ver datos/README.md)
.venv/bin/python scripts/limpiar.py        # 970.068 anuncios → 128.634 ventas útiles

.venv/bin/python -m pytest                 # pruebas
```

## Datos

Anuncios de [Properati Data](https://www.properati.com.co) publicados en Kaggle
([Property Listings for 5 South American Countries](https://www.kaggle.com/datasets/rmjacobsen/property-listings-for-5-south-american-countries)).
Gracias a Properati por publicar sus datos para uso libre. Son precios de **oferta** de 2019 y 2020.
