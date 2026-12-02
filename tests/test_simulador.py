"""Pruebas del simulador de las estaciones 4 y 5 dentro de la app."""
import pytest
from flask import Flask

from simulador_web import LOTE_SIM, estado_simulador, registrar_e1, reiniciar_simulador, simulador


@pytest.fixture
def cliente():
    app = Flask(__name__)
    app.register_blueprint(simulador)
    reiniciar_simulador()
    return app.test_client()


def test_estacion4_mueve_servo(cliente):
    assert cliente.post("/sim/estacion4/fruta", json={"id": 1, "calibre": "grande"}).status_code == 200
    e = estado_simulador()["estacion4"]
    assert e["recibidas"] == 1
    assert e["servo"] == "derecha"


def test_estacion5_cuenta_mensajes_v3(cliente):
    for tamano in ["pequeno", "mediano", "mediano"]:
        id_fruta = registrar_e1()
        r = cliente.post("/sim/e5/api/v1/ingest/e3", json={
            "id_lote": LOTE_SIM, "id_fruta": id_fruta, "estacion": "E3",
            "timestamp": "2026-12-02T10:00:00-03:00",
            "datos": {"diametro_mm": 60.0, "tamano": tamano}})
        assert r.status_code == 201
    e5 = estado_simulador()["estacion5"]
    assert (e5["total"], e5["chico"], e5["mediano"], e5["grande"]) == (3, 1, 2, 0)


def test_ruta_antigua_de_estacion5_ya_no_existe(cliente):
    assert cliente.post("/sim/estacion5/fruta", json={"id": 1, "calibre": "chico"}).status_code == 404


def test_json_invalido_es_400(cliente):
    assert cliente.post("/sim/estacion4/fruta", data="hola").status_code == 400
