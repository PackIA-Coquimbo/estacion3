"""
Envío a la Estación 5 (supervisión y trazabilidad)
--------------------------------------------------
E5 recibe un mensaje por mandarina con su contrato v3
(repo PackIA-Coquimbo/estacion5, docs/formato_datos/E3.json):

    POST {E5}/api/v1/ingest/e3
    {
      "id_lote": "LOTE-2026-11-A",
      "id_fruta": "M-0001",               <- lo asigna la Estación 1
      "estacion": "E3",
      "timestamp": "2026-12-02T15:30:05-03:00",
      "datos": {"diametro_mm": 64.0, "tamano": "mediano"}
    }

El id_fruta lo asigna E1, así que E3 se lo pregunta a E5: como la cinta lleva
una mandarina a la vez y en orden, a cada naranja que mide E3 le corresponde
la mandarina MÁS ANTIGUA del lote actual que E1 ya registró y que todavía no
tiene medida de E3.

Los envíos se hacen en orden, desde un hilo aparte (la cámara nunca espera a
la red). Si un envío falla, se reintenta con EXACTAMENTE el mismo mensaje,
sin cambiar el timestamp, para que E5 detecte los duplicados.
"""

import queue
import threading
import time
import warnings

warnings.filterwarnings("ignore", message="urllib3 v2")   # aviso inofensivo del Python del Mac
import requests

# Nuestros calibres -> nombres del contrato de E5
TAMANO_E5 = {"chico": "pequeno", "mediano": "mediano", "grande": "grande"}

TIEMPO_ESPERA_HTTP = 3.0      # segundos por petición
MAXIMO_INTENTOS = 30          # intentos de envío antes de rendirse (con espera creciente)
ESPERA_MAXIMA = 10.0          # espera máxima entre intentos (s)
ESPERA_ID_E1 = 20.0           # cuánto esperar a que E1 registre la mandarina (s)


def crear_mensaje_e3(id_lote, id_fruta, diametro_mm, calibre, momento):
    """Mensaje E3 con el contrato v3 de E5. momento: datetime con zona horaria."""
    return {
        "id_lote": id_lote,
        "id_fruta": id_fruta,
        "estacion": "E3",
        "timestamp": momento.isoformat(timespec="seconds"),
        "datos": {"diametro_mm": round(float(diametro_mm), 1), "tamano": TAMANO_E5[calibre]},
    }


class ClienteE5:
    """Consultas y envíos HTTP a la API de E5. url_base() devuelve, p. ej., http://192.168.0.10:8000"""

    def __init__(self, url_base):
        self.url_base = url_base

    def buscar_fruta_pendiente(self, ya_asignadas):
        """
        (id_lote, id_fruta) de la mandarina más antigua del lote actual que E1
        ya registró y que todavía no tiene medida de E3. None si no hay.
        """
        base = self.url_base()
        estado = requests.get(f"{base}/api/v1/estaciones/estado", timeout=TIEMPO_ESPERA_HTTP)
        estado.raise_for_status()
        id_lote = estado.json().get("id_lote")
        if not id_lote:
            return None
        lista = requests.get(f"{base}/api/v1/lotes/{id_lote}/frutas", params={"limit": 100},
                             timeout=TIEMPO_ESPERA_HTTP)
        lista.raise_for_status()
        pendientes = [f for f in lista.json().get("frutas", [])
                      if f.get("tamano") is None and f["id_fruta"] not in ya_asignadas]
        if not pendientes:
            return None
        # La más antigua: menor ingreso (timestamp de E1, al segundo) y, si empatan,
        # menor id (M-0001 antes que M-0002). No se usa el orden de la lista de E5:
        # con ingresos iguales los entrega por id ascendente.
        mas_antigua = min(pendientes, key=lambda f: (str(f.get("ingreso") or ""), f["id_fruta"]))
        return id_lote, mas_antigua["id_fruta"]

    def enviar(self, mensaje):
        """Devuelve (estado, detalle): "ok", "reintentar" (falla temporal) o "rechazado" (no sirve reintentar)."""
        try:
            r = requests.post(f"{self.url_base()}/api/v1/ingest/e3", json=mensaje, timeout=TIEMPO_ESPERA_HTTP)
        except requests.exceptions.RequestException as e:
            return "reintentar", f"sin conexión con E5 ({type(e).__name__})"
        if r.status_code == 201:
            return "ok", "duplicado" if r.json().get("duplicado") else "guardado"
        if r.status_code in (409, 422):
            return "rechazado", f"E5 rechazó el mensaje ({r.status_code}): {r.text[:200]}"
        return "reintentar", f"E5 respondió {r.status_code}"


class ColaE5:
    """
    Cola de envíos a E5, en orden y en un hilo aparte.
    agregar({"calibre", "diametro_mm", "momento"}) por cada naranja que cruza la línea.
    """

    def __init__(self, url_base, espera=1.0, espera_id=ESPERA_ID_E1):
        self.cliente = ClienteE5(url_base)
        self.espera = espera              # espera inicial entre intentos (s)
        self.espera_id = espera_id
        self.cola = queue.Queue()
        self.asignadas = set()            # id_fruta ya usados por esta estación
        self.candado = threading.Lock()
        self.datos = {"enviados": 0, "reintentos": 0, "errores": 0, "ultimo_error": "",
                      "ultimo_envio": None}
        threading.Thread(target=self._trabajar, daemon=True).start()

    def agregar(self, medida):
        self.cola.put(medida)

    def estado(self):
        with self.candado:
            datos = dict(self.datos)
        datos["pendientes"] = self.cola.unfinished_tasks
        return datos

    def esperar_vacia(self, segundos):
        """True si se terminaron todos los envíos antes de `segundos` (para pruebas)."""
        limite = time.time() + segundos
        while time.time() < limite:
            if self.cola.unfinished_tasks == 0:
                return True
            time.sleep(0.02)
        return False

    def _anotar(self, **cambios):
        with self.candado:
            for clave, valor in cambios.items():
                # los contadores se suman; los textos y el último mensaje se reemplazan
                self.datos[clave] = self.datos[clave] + valor if isinstance(valor, int) else valor

    def _trabajar(self):
        while True:
            medida = self.cola.get()
            try:
                self._enviar_una(medida)
            except Exception as e:          # nada debe detener el hilo de envíos
                self._anotar(errores=1, ultimo_error=f"Error inesperado al enviar a E5: {e}")
            finally:
                self.cola.task_done()

    def _enviar_una(self, medida):
        # 1. Averiguar qué mandarina es (id_fruta que asignó E1).
        #    Si E5 no responde, se espera sin límite (la naranja queda en la cola);
        #    el plazo para que E1 la registre corre solo mientras E5 sí responde.
        limite = time.time() + self.espera_id
        fruta = None
        while fruta is None:
            try:
                fruta = self.cliente.buscar_fruta_pendiente(self.asignadas)
            except requests.exceptions.RequestException as e:
                self._anotar(ultimo_error=f"Sin conexión con E5 ({type(e).__name__}); la naranja espera en la cola")
                limite = time.time() + self.espera_id
                time.sleep(self.espera)
                continue
            if fruta is None:
                if time.time() > limite:
                    self._anotar(errores=1, ultimo_error=(
                        f"E1 no ha registrado ninguna mandarina pendiente: no se envió a E5 la "
                        f"{medida['calibre']} de {medida['diametro_mm']:.1f} mm"))
                    return
                time.sleep(self.espera)
        id_lote, id_fruta = fruta
        self.asignadas.add(id_fruta)

        # 2. Enviar, reintentando con el mismo mensaje si falla
        mensaje = crear_mensaje_e3(id_lote, id_fruta, medida["diametro_mm"], medida["calibre"], medida["momento"])
        espera = self.espera
        for intento in range(MAXIMO_INTENTOS):
            resultado, detalle = self.cliente.enviar(mensaje)
            if resultado == "ok":
                self._anotar(enviados=1, ultimo_envio=mensaje)
                return
            if resultado == "rechazado":
                self._anotar(errores=1, ultimo_error=detalle)
                return
            self._anotar(reintentos=1, ultimo_error=detalle)
            time.sleep(espera)
            espera = min(espera * 2, ESPERA_MAXIMA)
        self._anotar(errores=1, ultimo_error=f"No se pudo enviar {id_fruta} a E5 después de {MAXIMO_INTENTOS} intentos")
