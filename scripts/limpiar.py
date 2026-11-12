"""Limpia los anuncios originales y guarda las ventas útiles en datos/ventas_limpias.csv (muestra el embudo).

Uso:  python scripts/limpiar.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from precio_vivienda import config as C                         # noqa: E402
from precio_vivienda.limpieza import leer_original, limpiar     # noqa: E402

if __name__ == "__main__":
    if not C.ORIGINAL.exists():
        sys.exit(f"Falta {C.ORIGINAL}: corra primero python scripts/bajar_datos.py")
    limpios, embudo = limpiar(leer_original())
    limpios.to_csv(C.LIMPIOS, index=False)
    (C.DATOS / "embudo.json").write_text(json.dumps([{"paso": p, "filas": n} for p, n in embudo], ensure_ascii=False, indent=1),
                                         encoding="utf-8")                                 # para la página («cómo se hizo»)
    inicio = embudo[0][1]
    for paso, filas in embudo:
        print(f"  {filas:>9,}  ({filas / inicio * 100:5.1f} %)  {paso}")
    print(f"Guardado {C.LIMPIOS}: {len(limpios):,} filas")
