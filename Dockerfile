# Imagen de la API + página web de «Precio de vivienda en Colombia».
# El modelo (modelos/precio_vivienda/) va DENTRO de la imagen: cada etiqueta lleva su modelo exacto
# y volver atrás es arrancar la etiqueta anterior. El modelo no está en git: se construye desde donde se entrenó.

# 1) Base: Linux con Python 3.13, versión liviana
FROM python:3.13-slim

# Salidas de Python sin búfer (los registros salen al instante) y sin archivos .pyc.
# Un solo hilo de cálculo: el servidor tiene 1 CPU y poca memoria.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1

WORKDIR /app

# 2) Librerías: primero solo la lista, así esta capa se reutiliza mientras no cambie
COPY requirements-api.txt .
RUN pip install --no-cache-dir -r requirements-api.txt

# 3) Código y página (cambian con frecuencia, por eso van después)
COPY src ./src
COPY api ./api
COPY web ./web

# 4) El modelo vigente (el .dockerignore deja afuera las versiones viejas y los datos)
COPY modelos/precio_vivienda ./modelos/precio_vivienda

# Usuario sin privilegios: el proceso no corre como root
RUN useradd --system --no-create-home --uid 10001 app
USER app

EXPOSE 8000

# Cada 30 s Docker llama a /api/salud; responde cuando el modelo ya cargó
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/salud', timeout=4)" || exit 1

# 0.0.0.0: escucha en todas las interfaces DEL CONTENEDOR (el puerto lo publica docker run -p).
# --root-path /vivienda: la API sabe que nginx la publica bajo /vivienda/ (para /api/docs).
# Un solo proceso, sin --workers: cada uno cargaría su propia copia del modelo en memoria.
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000", "--root-path", "/vivienda"]
