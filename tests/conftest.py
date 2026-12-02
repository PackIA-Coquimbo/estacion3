"""Configuración común de las pruebas (pytest)."""
import os
import sys

import cv2
import numpy as np
import pytest

CARPETA_PROYECTO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, CARPETA_PROYECTO)

import clasificador_naranjas as cn  # noqa: E402

VIDEO_PRUEBA = os.path.join(CARPETA_PROYECTO, "video_prueba_cinta.mp4")
ZONA_PRUEBA = [551, 134, 1400, 1007]          # zona con la que se hizo el video de prueba
ESCALA_PRUEBA = 0.2915604662874815


def imagen_vacia():
    """Imagen 1920x1080 gris oscuro, sin naranjas."""
    return np.full((1080, 1920, 3), 40, np.uint8)


def procesar_video(motor, ruta=VIDEO_PRUEBA):
    cap = cv2.VideoCapture(ruta)
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        motor.procesar(frame)
    cap.release()


@pytest.fixture
def motor_prueba(tmp_path, monkeypatch):
    """Motor que guarda lo que enviaría en motor.enviados, sin tocar los archivos del proyecto."""
    from motor_estacion3 import Motor
    monkeypatch.setattr(cn, "ARCHIVO_CONFIG", str(tmp_path / "configuracion.json"))
    enviados = []
    motor = Motor(enviar=lambda datos, destino: enviados.append((datos, destino)), carpeta=tmp_path)
    motor.enviados = enviados
    motor.usar_autocalibracion = False
    cn.ZONA_X1, cn.ZONA_Y1, cn.ZONA_X2, cn.ZONA_Y2 = ZONA_PRUEBA
    cn.ESCALA_FONDO = ESCALA_PRUEBA
    cn.CALIBRADO = True
    motor.fijar_direccion("derecha")
    motor.fijar_linea(0.6)
    return motor


@pytest.fixture(scope="module")
def servidor_web():
    """Servidor HTTP real (en un hilo) con el simulador de las estaciones 4 y 5. Devuelve su puerto."""
    import threading
    from flask import Flask
    from werkzeug.serving import make_server
    import simulador_web
    app = Flask(__name__)
    app.register_blueprint(simulador_web.simulador)
    servidor = make_server("127.0.0.1", 0, app, threaded=True)
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    yield servidor.server_port
    servidor.shutdown()


@pytest.fixture
def servidor_e5(servidor_web):
    """Dirección base de la Estación 5 simulada (equivale a http://192.168.0.10:8000)."""
    return f"http://127.0.0.1:{servidor_web}/sim/e5"
