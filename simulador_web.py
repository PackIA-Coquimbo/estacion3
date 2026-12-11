"""
Simulador de las estaciones 4 y 5 dentro de la app (pestaña "Simulador")
------------------------------------------------------------------------
  POST /sim/estacion4/fruta  -> muestra hacia dónde movería el servo

Estación 5: imita la API real de E5 (repo PackIA-Coquimbo/estacion5, contrato v3),
para probar sin su Raspberry. La dirección base simulada es /sim/e5 y equivale a
http://192.168.0.10:8000:
  GET  /sim/e5/api/v1/estaciones/estado        -> lote actual
  GET  /sim/e5/api/v1/lotes/<lote>/frutas      -> mandarinas registradas por E1
  POST /sim/e5/api/v1/ingest/e3                -> recibe nuestra medida (valida el contrato)

Como no está la Estación 1, el simulador también "registra" las mandarinas
(M-0001, M-0002, ...) a medida que E3 las pide.
"""

import json
import threading
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request

simulador = Blueprint("simulador", __name__)

# Posición del servo para cada calibre (igual que simulador_estaciones.py)
SERVO = {"chico": "izquierda", "mediano": "centro", "grande": "derecha", "revision": "sin mover"}
MAXIMO_REGISTRO = 30
LOTE_SIM = "LOTE-SIM"
TAMANOS_E5 = {"pequeno": "chico", "mediano": "mediano", "grande": "grande"}

candado = threading.Lock()
datos = {}


def reiniciar_simulador(auto_e1=True):
    with candado:
        datos.clear()
        datos["estacion4"] = {"recibidas": 0, "ultima": None, "servo": "-"}
        datos["estacion5"] = {"total": 0, "chico": 0, "mediano": 0, "grande": 0,
                              "recibidos": [], "intentos": []}
        datos["registro"] = []
        datos["frutas_e5"] = []          # mandarinas en E5, de la más antigua a la más nueva
        datos["siguiente_e1"] = 1
        datos["auto_e1"] = auto_e1
        datos["fallas"] = 0
        datos["vistos"] = set()


def estado_simulador():
    with candado:
        e5 = dict(datos["estacion5"])
        e5["recibidos"] = list(e5["recibidos"])
        e5["intentos"] = list(e5["intentos"])
        return {
            "estacion4": dict(datos["estacion4"]),
            "estacion5": e5,
            "registro": list(datos["registro"]),
        }


def registrar_e1(id_fruta=None, calidad="alta"):
    """Simula que la Estación 1 registró una mandarina en E5 (y la calidad que le dio E2)."""
    with candado:
        return _registrar_e1(id_fruta, calidad)


def _registrar_e1(id_fruta=None, calidad="alta"):
    if id_fruta is None:
        id_fruta = f"M-{datos['siguiente_e1']:04d}"
    datos["siguiente_e1"] += 1
    # Como en E5 real: el ingreso es el timestamp de E1 (al segundo), así que varias
    # mandarinas pueden quedar con el mismo ingreso
    ingreso = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    # La E2 simulada la revisa al tiro (calidad alta, salvo que se pida otra)
    datos["frutas_e5"].append({"id_fruta": id_fruta, "ingreso": ingreso, "calidad_visual": calidad,
                               "diametro_mm": None, "tamano": None})
    return id_fruta


def fallar_proximos_envios(cantidad):
    """Para probar los reintentos: la E5 simulada responde 503 las próximas `cantidad` veces."""
    with candado:
        datos["fallas"] = cantidad


def _anotar(texto):
    hora = datetime.now().strftime("%H:%M:%S")
    datos["registro"] = ([f"{hora}  {texto}"] + datos["registro"])[:MAXIMO_REGISTRO]


def _leer_fruta():
    """El JSON recibido, o None si no trae un calibre."""
    fruta = request.get_json(silent=True)
    if not isinstance(fruta, dict) or "calibre" not in fruta:
        return None
    return fruta


@simulador.route("/sim/estacion4/fruta", methods=["POST"])
def recibir_estacion4():
    fruta = _leer_fruta()
    if fruta is None:
        return jsonify(ok=False, mensaje="Se esperaba un JSON con 'calibre'"), 400
    servo = SERVO.get(fruta["calibre"], "?")
    with candado:
        e = datos["estacion4"]
        e["recibidas"] += 1
        e["ultima"] = fruta
        e["servo"] = servo
        _anotar(f"Estación 4: fruta {fruta.get('id', '?')} {fruta['calibre']} -> servo {servo}")
    return jsonify(ok=True)


# ---------------- Estación 5 simulada (contrato v3) ----------------
@simulador.route("/sim/e5/api/v1/estaciones/estado")
def e5_estado():
    return jsonify(id_lote=LOTE_SIM, ahora=datetime.now(timezone.utc).isoformat(), estaciones=[])


@simulador.route("/sim/e5/api/v1/lotes/<id_lote>/frutas")
def e5_frutas(id_lote):
    if id_lote != LOTE_SIM:
        return jsonify(detail="Lote no encontrado"), 404
    limite = min(max(int(request.args.get("limit", 20)), 1), 100)
    with candado:
        if datos["auto_e1"] and not any(f["tamano"] is None for f in datos["frutas_e5"]):
            _registrar_e1()                       # E1 "registra" la mandarina que viene
        # Mismo orden que E5 real (ORDER BY ingreso DESC, id_fruta ASC)
        frutas = sorted(datos["frutas_e5"], key=lambda f: f["id_fruta"])
        frutas = sorted(frutas, key=lambda f: f["ingreso"], reverse=True)[:limite]
        return jsonify(id_lote=id_lote, total_frutas=len(datos["frutas_e5"]), frutas=[dict(f) for f in frutas])


def _error_contrato_e3(m):
    """Texto del error si el mensaje no cumple el contrato v3 de E3; None si está bien."""
    if not isinstance(m, dict) or set(m) != {"id_lote", "id_fruta", "estacion", "timestamp", "datos"}:
        return "campos distintos a id_lote, id_fruta, estacion, timestamp, datos"
    if m["estacion"] != "E3":
        return "estacion debe ser 'E3'"
    if not (isinstance(m["id_lote"], str) and m["id_lote"] and isinstance(m["id_fruta"], str) and m["id_fruta"]):
        return "id_lote e id_fruta deben ser texto"
    try:
        if datetime.fromisoformat(str(m["timestamp"])).tzinfo is None:
            return "timestamp sin zona horaria"
    except ValueError:
        return "timestamp no es ISO 8601"
    d = m["datos"]
    if not isinstance(d, dict) or set(d) != {"diametro_mm", "tamano"}:
        return "datos debe tener solo diametro_mm y tamano"
    if isinstance(d["diametro_mm"], bool) or not isinstance(d["diametro_mm"], (int, float)) or d["diametro_mm"] <= 0:
        return "diametro_mm debe ser un número mayor que 0"
    if d["tamano"] not in TAMANOS_E5:
        return "tamano debe ser pequeno, mediano o grande"
    return None


@simulador.route("/sim/e5/api/v1/ingest/e3", methods=["POST"])
def e5_ingesta_e3():
    m = request.get_json(silent=True)
    with candado:
        e5 = datos["estacion5"]
        e5["intentos"] = (e5["intentos"] + [m])[-MAXIMO_REGISTRO:]     # los últimos, sin crecer sin fin
        if datos["fallas"] > 0:
            datos["fallas"] -= 1
            return jsonify(detail="Servicio no disponible (falla simulada)"), 503
        error = _error_contrato_e3(m)
        if error:
            _anotar(f"Estación 5: mensaje rechazado (422): {error}")
            return jsonify(detail=error), 422
        clave = json.dumps(m, sort_keys=True)
        respuesta = {"status": "success", "estacion": "E3", "id_lote": m["id_lote"], "id_fruta": m["id_fruta"],
                     "lectura_id": len(e5["recibidos"]) + 1, "duplicado": clave in datos["vistos"]}
        if respuesta["duplicado"]:
            return jsonify(respuesta), 201
        datos["vistos"].add(clave)
        fruta = next((f for f in datos["frutas_e5"] if f["id_fruta"] == m["id_fruta"]), None)
        if fruta is None:
            fruta = {"id_fruta": m["id_fruta"], "ingreso": m["timestamp"], "diametro_mm": None, "tamano": None}
            datos["frutas_e5"].append(fruta)
        fruta["diametro_mm"] = m["datos"]["diametro_mm"]
        fruta["tamano"] = m["datos"]["tamano"]
        e5["total"] += 1
        e5[TAMANOS_E5[m["datos"]["tamano"]]] += 1
        e5["recibidos"] = ([m] + e5["recibidos"])[:MAXIMO_REGISTRO]
        _anotar(f"Estación 5: {m['id_fruta']} {m['datos']['tamano']} {m['datos']['diametro_mm']} mm (total {e5['total']})")
    return jsonify(respuesta), 201


reiniciar_simulador()
