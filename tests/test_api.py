"""La API, con un modelo pequeño entrenado con datos inventados (no necesita el modelo real ni levantar el servidor)."""
import json

import joblib
import pytest
from fastapi.testclient import TestClient
from sklearn.model_selection import cross_val_predict

from datos_prueba import ventas
from precio_vivienda.evaluacion import metricas, pliegues, rango_desde_validacion, separar
from precio_vivienda.modelo import construir

BOGOTA = {"tipo": "Apartamento", "ciudad": "Bogotá D.C", "lat": 4.68, "lon": -74.05, "area_m2": 80, "banos": 2}


@pytest.fixture(scope="module")
def cliente(tmp_path_factory):
    carpeta = tmp_path_factory.mktemp("modelo")
    X_ent, X_prueba, y_ent, y_prueba = separar(ventas(600))
    rango = rango_desde_validacion(cross_val_predict(construir(arboles=20), X_ent, y_ent, cv=pliegues()), y_ent)
    rango["cobertura_en_prueba"] = 0.9
    modelo = construir(arboles=20).fit(X_ent, y_ent)
    joblib.dump(modelo, carpeta / "modelo.joblib")
    m = metricas(modelo.predict(X_prueba), y_prueba)
    ficha = {"modelo": "prueba", "datos": {"ventas": 600}, "prueba": m, "comparacion_prueba": {"Modelo": m},
             "por_rango_pct_mediano": {}, "cobertura_rango": 0.9}
    (carpeta / "rango.json").write_text(json.dumps(rango), encoding="utf-8")
    (carpeta / "ficha.json").write_text(json.dumps(ficha), encoding="utf-8")
    (carpeta / "ciudades.json").write_text(json.dumps([{"ciudad": "Bogotá D.C", "ventas": 200, "lat": 4.65, "lon": -74.07}]),
                                           encoding="utf-8")
    import os
    os.environ["MODELO_DIR"] = str(carpeta)
    from api.main import app
    with TestClient(app) as c:                                   # «with» corre el arranque (carga el modelo)
        yield c
    del os.environ["MODELO_DIR"]


def test_estimar_devuelve_estimado_y_rango(cliente):
    r = cliente.post("/estimar", json=BOGOTA)
    assert r.status_code == 200
    d = r.json()
    assert 0 < d["rango"]["bajo"] < d["estimado"] < d["rango"]["alto"]
    assert d["rango"]["confianza"] == 0.9 and d["avisos"] == []


def test_avisa_ciudad_con_pocos_datos_y_banos_faltantes(cliente):
    d = cliente.post("/estimar", json={**BOGOTA, "ciudad": "Villa de Leyva", "banos": None}).json()
    assert any("pocas ventas" in a for a in d["avisos"]) and any("baños" in a for a in d["avisos"])


@pytest.mark.parametrize("cambio, mensaje", [
    ({"tipo": "Lote"}, "Tipo de inmueble"),
    ({"area_m2": 3}, "área"),
    ({"lat": 40.7, "lon": -74.0}, "fuera de Colombia"),
])
def test_rechaza_datos_que_el_modelo_no_conoce(cliente, cambio, mensaje):
    r = cliente.post("/estimar", json={**BOGOTA, **cambio})
    assert r.status_code == 422 and mensaje in r.json()["detail"]


def test_errores_de_formato_en_espanol(cliente):
    sin_area = {k: v for k, v in BOGOTA.items() if k != "area_m2"}
    r = cliente.post("/estimar", json={**sin_area, "lat": "norte"})
    assert r.status_code == 422 and "area_m2" in r.json()["detail"] and "lat" in r.json()["detail"]


def test_opciones_modelo_y_salud(cliente):
    o = cliente.get("/opciones").json()
    assert "Apartamento" in o["tipos"] and o["ciudades"][0]["ciudad"] == "Bogotá D.C" and o["area_m2"]["minima"] == 15
    m = cliente.get("/modelo").json()
    assert {"prueba", "comparacion", "limites"} <= set(m) and len(m["limites"]) >= 3
    assert cliente.get("/salud").json() == {"estado": "ok", "modelo_cargado": True}


def test_la_documentacion_existe(cliente):
    assert cliente.get("/docs").status_code == 200
