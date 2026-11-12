"""Baja de Kaggle los anuncios de Colombia (co_properties.csv, ~540 MB) a datos/.

Necesita `kagglehub` y su token de Kaggle en la variable KAGGLE_API_TOKEN (kaggle.com → Settings → API).
Uso:  python scripts/bajar_datos.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from precio_vivienda import config as C                         # noqa: E402

if __name__ == "__main__":
    import kagglehub
    C.DATOS.mkdir(exist_ok=True)
    print(f"Bajando {C.ORIGINAL.name} de {C.DATASET_KAGGLE} (unos 540 MB)...", flush=True)
    kagglehub.dataset_download(C.DATASET_KAGGLE, path=C.ORIGINAL.name, output_dir=str(C.DATOS))
    print(f"Listo: {C.ORIGINAL} ({C.ORIGINAL.stat().st_size / 1e6:.0f} MB)")
