# Datos

Esta carpeta no se sube al repositorio (ver `.gitignore`). Se llena con:

```bash
python scripts/bajar_datos.py    # co_properties.csv: anuncios de Colombia de Properati (~540 MB)
python scripts/limpiar.py        # ventas_limpias.csv: 128.634 ventas útiles
```

**Fuente:** [Property Listings for 5 South American Countries](https://www.kaggle.com/datasets/rmjacobsen/property-listings-for-5-south-american-countries)
(Kaggle), que reúne datos de **Properati Data**, la división de datos del portal inmobiliario Properati. Properati permite
usar sus datos libremente dando crédito. Son anuncios publicados en 2019 y 2020: **precios de oferta**, no de venta.

`bajar_datos.py` necesita el paquete `kagglehub` y un token de Kaggle en la variable `KAGGLE_API_TOKEN`
(kaggle.com → Settings → API → crear token).
