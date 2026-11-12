"""El ajuste a precios de hoy con el IPVU: promedio ponderado por anuncios y factor."""
import pandas as pd
import pytest

from precio_vivienda.ajuste import calcular, leer_ipvu


def ipvu():
    d = pd.DataFrame({"periodo": pd.to_datetime(["2019-03-31", "2019-06-30", "2026-06-30"]),
                      "ipvu_nominal": [100.0, 200.0, 300.0], "ipvu_real": [100.0, 100.0, 110.0]})
    return d.assign(trimestre=d["periodo"].dt.to_period("Q")).set_index("trimestre")


def test_promedio_ponderado_por_cuantos_anuncios_hay_en_cada_trimestre():
    fechas = ["2019-02-10"] * 3 + ["2019-05-20"]                 # 3 anuncios en el 1.er trimestre y 1 en el 2.º
    a = calcular(fechas, ipvu())
    assert a["factor"] == pytest.approx(300 / 125)                # (3·100 + 1·200) / 4 = 125
    assert a["variacion_pct"] == pytest.approx(140.0) and a["variacion_real_pct"] == pytest.approx(10.0)
    assert a["fecha_indice_texto"] == "junio de 2026" and a["periodo_datos"] == "febrero de 2019 a mayo de 2019"


def test_avisa_si_al_indice_le_faltan_trimestres():
    with pytest.raises(ValueError, match="faltan"):
        calcular(["2018-12-01"], ipvu())


def test_la_serie_del_banco_de_la_republica_cubre_los_anuncios():
    d = leer_ipvu()
    assert {pd.Period(f"2019Q{q}") for q in (1, 2, 3, 4)} | {pd.Period("2020Q1")} <= set(d.index)
    assert d["periodo"].is_monotonic_increasing
