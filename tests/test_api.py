"""La API, con un modelo pequeño entrenado con datos inventados (no necesita el modelo real ni levantar el servidor)."""
import json

import joblib
import numpy as np
import pytest
from fastapi.testclient import TestClient
from sklearn.model_selection import cross_val_predict

from datos_prueba import ventas
from precio_vivienda.evaluacion import banos_comunes, importancia, metricas, pliegues, rango_desde_validacion, separar
from precio_vivienda.modelo import construir
from precio_vivienda.zonas import PrecioPorZona

BOGOTA = {"tipo": "Apartamento", "ciudad": "Bogotá D.C", "lat": 4.68, "lon": -74.05, "area_m2": 80, "banos": 2}


@pytest.fixture(scope="module")
def cliente(tmp_path_factory):
    carpeta = tmp_path_factory.mktemp("modelo")
    X_ent, X_prueba, y_ent, y_prueba = separar(ventas(2000))           # suficientes para tener ventas cerca de cada punto
    rango = rango_desde_validacion(cross_val_predict(construir(arboles=20), X_ent, y_ent, cv=pliegues()), y_ent)
    rango["cobertura_en_prueba"] = 0.9
    modelo = construir(arboles=20).fit(X_ent, y_ent)
    joblib.dump(modelo, carpeta / "modelo.joblib")
    m = metricas(modelo.predict(X_prueba), y_prueba)
    ficha = {"modelo": "prueba", "datos": {"ventas": 600}, "prueba": m, "comparacion_prueba": {"Modelo": m},
             "por_rango_pct_mediano": {}, "cobertura_rango": 0.9,
             "importancia": importancia(modelo, X_prueba, y_prueba, repeticiones=1),
             "embudo": [{"paso": "Anuncios originales", "filas": 1000}, {"paso": "Con coordenadas", "filas": 600}]}
    (carpeta / "rango.json").write_text(json.dumps(rango), encoding="utf-8")
    (carpeta / "ajuste.json").write_text(json.dumps({"factor": 1.5, "variacion_pct": 50.0, "variacion_real_pct": 1.0,
                                                     "fecha_indice": "2026-06-30", "fecha_indice_texto": "junio de 2026",
                                                     "periodo_datos": "marzo de 2019 a marzo de 2020", "fuente": "IPVU"}), encoding="utf-8")
    PrecioPorZona.desde_ventas(X_ent, y_ent).guardar(carpeta / "zonas.json")
    tipos = ["Apartamento", "Casa", "Oficina", "Local comercial"]
    np.savez_compressed(carpeta / "vecindario.npz", lat=X_ent["lat"].to_numpy(np.float32), lon=X_ent["lon"].to_numpy(np.float32),
                        tipo=X_ent["property_type"].map(tipos.index).to_numpy(np.int8), area=X_ent["surface_total"].to_numpy(np.float32),
                        ppm=(np.asarray(y_ent, float) / X_ent["surface_total"].to_numpy(float)).astype(np.float32),
                        banos=X_ent["bathrooms"].fillna(-1).to_numpy(np.int8))
    (carpeta / "banos_comunes.json").write_text(json.dumps(banos_comunes(X_ent)), encoding="utf-8")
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
    r = cliente.post("/api/estimar", json=BOGOTA)
    assert r.status_code == 200
    d = r.json()
    assert 0 < d["rango"]["bajo"] < d["estimado"] < d["rango"]["alto"]
    assert d["rango"]["confianza"] == 0.9
    assert not any("1.500 millones" in a or "pocas ventas de «" in a or "Sin el número de baños" in a for a in d["avisos"])


def test_avisa_ciudad_con_pocos_datos_y_banos_faltantes(cliente):
    d = cliente.post("/api/estimar", json={**BOGOTA, "ciudad": "Villa de Leyva", "banos": None}).json()
    assert any("pocas ventas" in a for a in d["avisos"]) and any("baños" in a for a in d["avisos"])


@pytest.mark.parametrize("cambio, mensaje", [
    ({"tipo": "Lote"}, "Tipo de inmueble"),
    ({"area_m2": 3}, "área"),
    ({"lat": 40.7, "lon": -74.0}, "fuera de Colombia"),
])
def test_rechaza_datos_que_el_modelo_no_conoce(cliente, cambio, mensaje):
    r = cliente.post("/api/estimar", json={**BOGOTA, **cambio})
    assert r.status_code == 422 and mensaje in r.json()["detail"]


def test_errores_de_formato_en_espanol(cliente):
    sin_area = {k: v for k, v in BOGOTA.items() if k != "area_m2"}
    r = cliente.post("/api/estimar", json={**sin_area, "lat": "norte"})
    assert r.status_code == 422 and "area_m2" in r.json()["detail"] and "lat" in r.json()["detail"]


def test_opciones_modelo_y_salud(cliente):
    o = cliente.get("/api/opciones").json()
    assert "Apartamento" in o["tipos"] and o["ciudades"][0]["ciudad"] == "Bogotá D.C" and o["area_m2"]["minima"] == 15
    m = cliente.get("/api/modelo").json()
    assert {"prueba", "comparacion", "limites"} <= set(m) and len(m["limites"]) >= 3
    assert cliente.get("/api/salud").json() == {"estado": "ok", "modelo_cargado": True}


def test_la_documentacion_existe(cliente):
    assert cliente.get("/api/docs").status_code == 200 and cliente.get("/api/openapi.json").status_code == 200


def test_la_explicacion_va_de_la_regla_simple_al_modelo(cliente):
    d = cliente.post("/api/estimar", json=BOGOTA).json()
    e = d["explicacion"]
    assert e["nivel"] in {"zona", "ciudad", "tipo", "todo"} and e["ventas_referencia"] > 0
    assert abs(e["precio_referencia"] - e["precio_m2_referencia"] * BOGOTA["area_m2"]) <= BOGOTA["area_m2"]   # redondeo
    assert abs(e["ajuste_modelo_pct"] - (d["estimado"] / e["precio_referencia"] - 1) * 100) < 0.1


def test_curva_de_precio_por_area(cliente):
    puntos = cliente.post("/api/curva", json=BOGOTA).json()
    areas = [p["area_m2"] for p in puntos]
    assert areas == sorted(areas) and BOGOTA["area_m2"] in areas and len(puntos) >= 20
    assert 15 <= areas[0] and areas[-1] <= 1000
    assert all(p["bajo"] < p["estimado"] < p["alto"] for p in puntos)
    assert cliente.post("/api/curva", json={**BOGOTA, "area_m2": 3}).status_code == 422


def test_la_pagina_del_proyecto_y_la_app_se_sirven(cliente):
    r = cliente.get("/")
    assert r.status_code == 200 and "Probar la app" in r.text                # la página que explica el proyecto
    assert cliente.get("/proyecto.js").status_code == 200 and cliente.get("/comun.css").status_code == 200
    app = cliente.get("/app/")
    assert app.status_code == 200 and "¿Cuánto vale un inmueble en Colombia?" in app.text
    assert cliente.get("/app/app.js").status_code == 200 and cliente.get("/app/estilos.css").status_code == 200
    assert cliente.get("/api/docs").status_code == 200
    assert cliente.post("/api/estimar", json=BOGOTA).status_code == 200      # la API sigue funcionando con las páginas montadas


def test_zona_da_el_area_tipica_de_cada_tipo(cliente):
    z = cliente.get("/api/zona", params={"lat": 4.65, "lon": -74.07, "tipo": "Casa"}).json()
    assert z["ventas_tipo"] >= 5 and 30 <= z["area_tipica"] <= 300 and z["radio_km"] == 1.5
    assert cliente.get("/api/zona", params={"lat": 4.65, "lon": -74.07, "tipo": "Lote"}).status_code == 422


def test_no_da_precio_sin_ventas_del_mismo_tipo_cerca(cliente):
    lejos = {**BOGOTA, "lat": 10.4, "lon": -75.5}                    # Cartagena: sin ventas en los datos de prueba
    for ruta in ("/api/estimar", "/api/curva"):
        r = cliente.post(ruta, json=lejos)
        assert r.status_code == 422
        d = r.json()["detail"]
        assert d["codigo"] == "sin_ventas_cerca" and "no hay ventas de apartamentos a menos de 1,5 km" in d["mensaje"].lower()


def test_avisa_fuerte_con_pocas_ventas_del_mismo_tipo_cerca(cliente, monkeypatch):
    from api.main import estado
    real = estado["estimador"].vecindario
    def pocas(*args, **kw):
        z = real(*args, **kw)
        return {**z, "ventas_tipo": 3, "parecidas": 1}
    monkeypatch.setattr(estado["estimador"], "vecindario", pocas)
    d = cliente.post("/api/estimar", json=BOGOTA).json()
    assert any("solo 3 ventas de apartamentos" in a and "25 %" in a for a in d["avisos"])
    assert not any("de un tamaño parecido" in a for a in d["avisos"])    # el aviso fuerte reemplaza al de tamaño


def test_avisa_cuando_hay_pocas_ventas_parecidas_cerca(cliente, monkeypatch):
    from api.main import estado
    real = estado["estimador"].vecindario
    monkeypatch.setattr(estado["estimador"], "vecindario", lambda *a, **k: {**real(*a, **k), "ventas_tipo": 50, "parecidas": 4})
    d = cliente.post("/api/estimar", json=BOGOTA).json()             # bastantes ventas cerca, pero pocas de un tamaño parecido
    assert any("hay solo 4 apartamentos de un tamaño parecido" in a and "1,5 km" in a for a in d["avisos"])
    assert not any("25 %" in a for a in d["avisos"])


def test_lo_que_hay_en_la_zona(cliente):
    z = cliente.post("/api/estimar", json=BOGOTA).json()["zona"]
    assert z["area_parecida"] == [56, 104] and z["ventas_tipo"] >= z["parecidas"] >= 0
    assert z["precio_m2_tipico"] > 0 and {o["tipo"] for o in z["otros"]} == {"Casa", "Oficina", "Local comercial"}


def test_envia_el_precio_del_modelo_y_el_de_hoy(cliente):
    d = cliente.post("/api/estimar", json=BOGOTA).json()
    assert abs(d["hoy"]["estimado"] - d["estimado"] * 1.5) <= 1 and abs(d["hoy"]["alto"] - d["rango"]["alto"] * 1.5) <= 1
    assert d["ajuste"]["fecha_indice_texto"] == "junio de 2026"
    assert cliente.get("/api/modelo").json()["ajuste"]["factor"] == 1.5


def test_modelo_dice_que_pesa_mas_y_como_se_hizo(cliente):
    m = cliente.get("/api/modelo").json()
    nombres = [i["variable"] for i in m["importancia"]]
    assert set(nombres) == {"Área", "Ubicación exacta", "Ciudad", "Baños", "Tipo de inmueble"}
    assert nombres[0] == "Área"                                   # en los datos inventados el precio sale sobre todo del área
    assert [e["filas"] for e in m["embudo"]] == [1000, 600]


def test_avisa_combinacion_poco_comun_y_da_la_tabla_de_banos(cliente):
    # en los datos inventados los baños son ~área/60: 50 m² con 4 baños no existe
    raro = cliente.post("/api/estimar", json={**BOGOTA, "area_m2": 50, "banos": 4}).json()
    assert raro["combinacion"]["ventas_pais"] < 30 and any("casi no hay" in a for a in raro["avisos"])
    normal = cliente.post("/api/estimar", json={**BOGOTA, "area_m2": 120, "banos": 2}).json()
    assert not any("casi no hay" in a for a in normal["avisos"])
    tabla = cliente.get("/api/opciones").json()["banos_comunes"]
    assert "Apartamento" in tabla and all({"desde", "hasta", "maximo"} <= set(f) for f in tabla["Apartamento"])
