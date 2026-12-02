"""Pruebas del envío a la Estación 5 con su contrato v3 (docs/formato_datos/E3.json del repo estacion5)."""
import time
from datetime import datetime, timedelta, timezone

import pytest
from flask import Flask

import simulador_web as sw
from envio_e5 import ClienteE5, ColaE5, crear_mensaje_e3


def medida(calibre, diametro, momento=None):
    momento = momento or datetime.now().astimezone()
    return {"calibre": calibre, "diametro_mm": diametro, "momento": momento}


def recibidos_e3():
    """Mensajes E3 que guardó la E5 simulada, del más antiguo al más nuevo."""
    return list(reversed(sw.estado_simulador()["estacion5"]["recibidos"]))


def test_mensaje_e3_formato_v3():
    momento = datetime(2026, 12, 2, 15, 30, 5, tzinfo=timezone(timedelta(hours=-3)))
    mensaje = crear_mensaje_e3("LOTE-1", "M-0007", 61.84, "chico", momento)
    assert mensaje == {
        "id_lote": "LOTE-1",
        "id_fruta": "M-0007",
        "estacion": "E3",
        "timestamp": "2026-12-02T15:30:05-03:00",
        "datos": {"diametro_mm": 61.8, "tamano": "pequeno"},
    }


def test_cliente_toma_la_mandarina_mas_antigua_sin_e3(servidor_e5):
    sw.reiniciar_simulador(auto_e1=False)
    sw.registrar_e1("M-0001")
    sw.registrar_e1("M-0002")
    cliente = ClienteE5(lambda: servidor_e5)
    assert cliente.buscar_fruta_pendiente(set()) == ("LOTE-SIM", "M-0001")
    assert cliente.buscar_fruta_pendiente({"M-0001"}) == ("LOTE-SIM", "M-0002")


def test_cliente_ordena_por_ingreso_y_luego_por_id(servidor_e5):
    # E5 lista por ingreso (más nuevo primero) y, si empatan, por id ascendente:
    # no sirve tomar "el último de la lista"
    sw.reiniciar_simulador(auto_e1=False)
    for id_fruta, ingreso in [("M-0003", "2026-12-02T18:00:05+00:00"), ("M-0001", "2026-12-02T18:00:07+00:00"),
                              ("M-0002", "2026-12-02T18:00:07+00:00")]:
        sw.registrar_e1(id_fruta)
        sw.datos["frutas_e5"][-1]["ingreso"] = ingreso
    cliente = ClienteE5(lambda: servidor_e5)
    assert cliente.buscar_fruta_pendiente(set()) == ("LOTE-SIM", "M-0003")
    assert cliente.buscar_fruta_pendiente({"M-0003"}) == ("LOTE-SIM", "M-0001")
    assert cliente.buscar_fruta_pendiente({"M-0003", "M-0001"}) == ("LOTE-SIM", "M-0002")


def test_cola_envia_en_orden_con_el_id_de_e1(servidor_e5):
    sw.reiniciar_simulador(auto_e1=False)
    sw.registrar_e1("M-0001")
    sw.registrar_e1("M-0002")
    cola = ColaE5(lambda: servidor_e5, espera=0.05)
    cola.agregar(medida("chico", 45.0))
    cola.agregar(medida("grande", 70.8))
    assert cola.esperar_vacia(10)
    assert [(m["id_fruta"], m["datos"]["tamano"], m["datos"]["diametro_mm"]) for m in recibidos_e3()] == [
        ("M-0001", "pequeno", 45.0),
        ("M-0002", "grande", 70.8),
    ]
    assert cola.estado()["enviados"] == 2


def test_cola_reintenta_con_el_mismo_mensaje(servidor_e5):
    sw.reiniciar_simulador(auto_e1=False)
    sw.registrar_e1("M-0001")
    sw.fallar_proximos_envios(2)                   # la E5 simulada responde 503 dos veces
    cola = ColaE5(lambda: servidor_e5, espera=0.05)
    cola.agregar(medida("mediano", 62.4))
    assert cola.esperar_vacia(10)
    intentos = sw.estado_simulador()["estacion5"]["intentos"]
    assert len(intentos) == 3
    assert intentos[0] == intentos[1] == intentos[2]   # mismo JSON, mismo timestamp
    assert len(recibidos_e3()) == 1
    assert cola.estado()["reintentos"] == 2


def test_cola_avisa_si_e1_no_registro_la_mandarina(servidor_e5):
    sw.reiniciar_simulador(auto_e1=False)
    cola = ColaE5(lambda: servidor_e5, espera=0.05, espera_id=0.3)
    cola.agregar(medida("grande", 70.0))
    assert cola.esperar_vacia(10)
    estado = cola.estado()
    assert estado["enviados"] == 0
    assert estado["errores"] == 1
    assert "E1" in estado["ultimo_error"]


def test_cola_espera_si_e5_esta_apagada_y_envia_cuando_vuelve(servidor_e5):
    # E5 sin conexión más tiempo que espera_id: la naranja NO se pierde ni se culpa a E1
    sw.reiniciar_simulador(auto_e1=False)
    sw.registrar_e1("M-0001")
    vuelve = time.time() + 1.0
    url = lambda: servidor_e5 if time.time() > vuelve else "http://127.0.0.1:9"   # puerto cerrado
    cola = ColaE5(url, espera=0.05, espera_id=0.3)
    cola.agregar(medida("chico", 50.0))
    time.sleep(0.6)
    assert "E5" in cola.estado()["ultimo_error"]          # mientras tanto avisa que E5 no responde
    assert cola.esperar_vacia(10)
    assert [m["id_fruta"] for m in recibidos_e3()] == ["M-0001"]
    assert cola.estado()["errores"] == 0


def test_e5_simulada_rechaza_formato_antiguo():
    app = Flask(__name__)
    app.register_blueprint(sw.simulador)
    sw.reiniciar_simulador(auto_e1=False)
    sw.registrar_e1("M-0001")
    cliente = app.test_client()
    antiguo = {"estacion": 3, "id": 1, "calibre": "chico", "diametro_mm": 45.0, "hora": "2026-12-02 15:00:00"}
    assert cliente.post("/sim/e5/api/v1/ingest/e3", json=antiguo).status_code == 422
    v3 = crear_mensaje_e3("LOTE-SIM", "M-0001", 45.0, "chico", datetime.now().astimezone())
    con_extra = dict(v3, calibre="chico")
    assert cliente.post("/sim/e5/api/v1/ingest/e3", json=con_extra).status_code == 422
    assert cliente.post("/sim/e5/api/v1/ingest/e3", json=v3).status_code == 201


def test_motor_envia_el_video_a_e5_con_ids_de_e1(tmp_path, monkeypatch, servidor_web):
    import clasificador_naranjas as cn
    from conftest import ESCALA_PRUEBA, ZONA_PRUEBA, procesar_video
    from motor_estacion3 import Motor
    monkeypatch.setattr(cn, "ARCHIVO_CONFIG", str(tmp_path / "configuracion.json"))
    monkeypatch.setattr(cn, "USAR_YOLO", False)
    sw.reiniciar_simulador(auto_e1=True)
    motor = Motor(carpeta=tmp_path)                 # envío real por HTTP
    motor.usar_autocalibracion = False
    motor.puerto = servidor_web
    cn.ZONA_X1, cn.ZONA_Y1, cn.ZONA_X2, cn.ZONA_Y2 = ZONA_PRUEBA
    cn.ESCALA_FONDO, cn.CALIBRADO = ESCALA_PRUEBA, True
    motor.fijar_direccion("derecha")
    motor.fijar_linea(0.6)
    motor.fijar_simulador(True)
    procesar_video(motor)
    assert motor.cola_e5.esperar_vacia(15)
    assert [(m["id_fruta"], m["datos"]["tamano"]) for m in recibidos_e3()] == [
        ("M-0001", "pequeno"), ("M-0002", "grande"), ("M-0003", "mediano")]
    assert motor.estado()["e5"]["enviados"] == 3


def test_url_de_e5_es_la_base_de_su_api(motor_prueba):
    motor_prueba.fijar_urls("http://10.0.0.4:5004/fruta", "http://192.168.0.10:8000")
    motor_prueba.fijar_simulador(False)
    assert motor_prueba.url_estacion("estacion5") == "http://192.168.0.10:8000"
    motor_prueba.fijar_simulador(True)
    assert motor_prueba.url_estacion("estacion5") == "http://127.0.0.1:8000/sim/e5"
