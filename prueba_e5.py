"""
Prueba de conexión con la Estación 5
------------------------------------
Envía unas mandarinas de prueba a la API de E5 con NUESTRO mismo código de
envío (envio_e5.py), en el lote de prueba que pidió E5. No usa la cámara ni
pide el id_fruta a E5: los id de prueba los pone este script (E3-0002, E3-0003...).

Uso (con el venv activado, en la carpeta estacion3):
    python3 prueba_e5.py                         -> E3-0002, E3-0003 y E3-0004 en PRUEBA-E3
    python3 prueba_e5.py --desde 5 --cantidad 2  -> E3-0005 y E3-0006
    python3 prueba_e5.py --url http://192.168.0.10:8000 --lote PRUEBA-E3

Cada id_fruta se usa una sola vez: en la siguiente prueba usen --desde con un
número que no hayan usado. Después revisen en http://192.168.0.10:8000/#comunicaciones
"""

import argparse
from datetime import datetime

from envio_e5 import ClienteE5, crear_mensaje_e3

URL_E5 = "http://192.168.0.10:8000"
# Una mandarina de cada calibre, en orden: chica, mediana, grande
MEDIDAS = [("chico", 55.2), ("mediano", 62.0), ("grande", 68.4)]


def enviar_prueba(url, lote, desde=2, cantidad=3):
    """Envía `cantidad` mandarinas de prueba. Devuelve [(id_fruta, resultado, detalle), ...]."""
    cliente = ClienteE5(lambda: url.rstrip("/"))
    resultados = []
    for i in range(cantidad):
        id_fruta = f"E3-{desde + i:04d}"
        calibre, diametro = MEDIDAS[i % len(MEDIDAS)]
        mensaje = crear_mensaje_e3(lote, id_fruta, diametro, calibre, datetime.now().astimezone())
        resultado, detalle = cliente.enviar(mensaje)
        resultados.append((id_fruta, resultado, detalle))
    return resultados


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Prueba de envío a la Estación 5")
    parser.add_argument("--url", default=URL_E5, help="base de la API de E5")
    parser.add_argument("--lote", default="PRUEBA-E3")
    parser.add_argument("--desde", type=int, default=2, help="número del primer id_fruta (E3-0002)")
    parser.add_argument("--cantidad", type=int, default=3)
    args = parser.parse_args()

    print(f"Enviando a {args.url}/api/v1/ingest/e3, lote {args.lote}")
    for id_fruta, resultado, detalle in enviar_prueba(args.url, args.lote, args.desde, args.cantidad):
        marca = "OK " if resultado == "ok" else "ERROR"
        print(f"  {marca} {id_fruta}: {detalle}")
    print(f"Revisen en {args.url}/#comunicaciones (botón Actualizar logs)")
