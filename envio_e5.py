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
CALIDADES_BUENAS = ("alta", "media")   # calidad_visual de E2 de las naranjas que siguen a nuestra cinta
CADA_CUANTO_VER_E1 = 1.0      # cada cuántos segundos se piden a E5 los id de E1 para mostrarlos en pantalla
ESPERA_ID_E1 = 20.0           # cuánto esperar a que E1 registre la mandarina (s)
MAXIMO_EN_TRANSITO = 5        # mandarinas de E1 sin medida que es normal ver (entre E1 y E3);
                              # si hay más, se avisa "posible desfase" de id_fruta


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
        # Resultado de la última consulta, para detectar un desfase de id_fruta:
        # cuántas mandarinas de E1 siguen sin medida y si E5 mostró la lista completa
        self.ultima_consulta = {"pendientes": 0, "lista_incompleta": False}

    def buscar_fruta_pendiente(self, ya_asignadas):
        """
        (id_lote, id_fruta) de la mandarina buena más antigua del lote actual
        que todavía no tiene medida de E3. None si no hay.
        """
        resultado = self.frutas_pendientes(ya_asignadas)
        if resultado is None or not resultado[1]:
            return None
        return resultado[0], resultado[1][0]

    def frutas_pendientes(self, ya_asignadas):
        """
        (id_lote, [id_fruta, ...]) de las mandarinas del lote actual que E1 ya
        registró, que E2 dejó como buenas (calidad alta o media) y que todavía no
        tienen medida de E3, de la más antigua a la más nueva. None si E5 no
        tiene un lote activo.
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
        respuesta = lista.json()
        frutas = respuesta.get("frutas", [])
        # Solo las buenas: E2 ya las revisó con calidad alta o media (las malas no llegan a
        # nuestra cinta, y si E2 todavía no la revisa, se espera a que lo haga)
        pendientes = [f for f in frutas if f.get("tamano") is None and f["id_fruta"] not in ya_asignadas
                      and f.get("calidad_visual") in CALIDADES_BUENAS]
        # E5 entrega solo las 100 más nuevas: si hay más y la más antigua que mostró sigue
        # sin medida, puede haber otras más antiguas que no vemos
        incompleta = respuesta.get("total_frutas", len(frutas)) > len(frutas) and bool(pendientes) \
            and min(frutas, key=_orden)["id_fruta"] in {f["id_fruta"] for f in pendientes}
        self.ultima_consulta = {"pendientes": max(len(pendientes) - 1, 0), "lista_incompleta": incompleta}
        # De la más antigua a la más nueva: menor ingreso (timestamp de E1) y, si
        # empatan, menor id (M-0001 antes que M-0002). No se usa el orden de la
        # lista de E5: con ingresos iguales los entrega por id ascendente.
        return id_lote, [f["id_fruta"] for f in sorted(pendientes, key=_orden)]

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


def _orden(fruta):
    """Clave para ordenar de la más antigua a la más nueva (E5 entrega el ingreso en UTC)."""
    return str(fruta.get("ingreso") or ""), fruta["id_fruta"]


class ColaE5:
    """
    Cola de envíos a E5, en orden y en un hilo aparte.
    agregar({"calibre", "diametro_mm", "momento"}) por CADA naranja que cruza la línea,
    también las de revisión: su id_fruta se descarta sin enviarlo, para que las
    siguientes no se corran un lugar.

    estado()["situacion"]:
      "sin envíos" · "ok" · "esperando E5" (no responde) · "esperando E1" (no hay
      mandarina registrada) · "posible desfase" (quedan muchas mandarinas de E1 sin
      medida: los id_fruta podrían estar corridos) · "error al enviar"
    """

    def __init__(self, url_base, espera=1.0, espera_id=ESPERA_ID_E1):
        self.cliente = ClienteE5(url_base)
        self.espera = espera              # espera inicial entre intentos (s)
        self.espera_id = espera_id
        self.cola = queue.Queue()
        self.asignadas = set()            # id_fruta ya usados por esta estación
        self.sin_id = 0                   # naranjas en la cola que todavía no tienen id_fruta
        self.proximos = []                # id de E1 sin medida, según la última consulta (para la pantalla)
        self.candado = threading.Lock()
        self.datos = {"enviados": 0, "reintentos": 0, "errores": 0, "sin_medida": 0,
                      "ultimo_error": "", "ultimo_envio": None, "situacion": "sin envíos",
                      "pendientes_e1": 0}
        threading.Thread(target=self._trabajar, daemon=True).start()
        threading.Thread(target=self._vigilar_e1, args=(url_base,), daemon=True).start()

    def agregar(self, medida):
        with self.candado:
            self.sin_id += 1
        self.cola.put(medida)

    def _vigilar_e1(self, url_base):
        """Pide a E5, cada segundo, los id de E1 sin medida (solo para mostrarlos en pantalla)."""
        cliente = ClienteE5(url_base)     # otro cliente, para no tocar el que se usa al enviar
        while True:
            try:
                resultado = cliente.frutas_pendientes(set())
                self.proximos = resultado[1] if resultado else []
            except Exception:
                self.proximos = []
            time.sleep(CADA_CUANTO_VER_E1)

    def ids_siguientes(self):
        """
        id_fruta que les van a tocar a las próximas naranjas que crucen la línea,
        en orden. Se saltan los ya usados y los que esperan las naranjas que ya
        cruzaron y siguen en la cola sin id.
        """
        with self.candado:
            sin_id = self.sin_id
        libres = [i for i in self.proximos if i not in self.asignadas]
        return libres[sin_id:]

    def reiniciar(self):
        """Olvida los id_fruta usados (al cambiar de E5 o encender/apagar el simulador)."""
        self.asignadas = set()
        self.proximos = []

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
                if isinstance(valor, int) and clave != "pendientes_e1":
                    self.datos[clave] += valor
                else:
                    self.datos[clave] = valor

    def _trabajar(self):
        while True:
            medida = self.cola.get()
            try:
                self._enviar_una(medida)
            except Exception as e:          # nada debe detener el hilo de envíos
                self._anotar(errores=1, situacion="error al enviar",
                             ultimo_error=f"Error inesperado al enviar a E5: {e}")
            finally:
                self.cola.task_done()

    def _anotar_exito(self, **cambios):
        consulta = self.cliente.ultima_consulta
        desfase = consulta["pendientes"] > MAXIMO_EN_TRANSITO or consulta["lista_incompleta"]
        self._anotar(ultimo_error="", pendientes_e1=consulta["pendientes"],
                     situacion="posible desfase" if desfase else "ok", **cambios)

    def _buscar_id(self, medida):
        """
        (id_lote, id_fruta) para esta naranja, o None si E1 no la registró a tiempo.
        Si E5 no responde se espera sin límite (la naranja queda en la cola); el plazo
        para E1 corre desde que la naranja cruzó la línea y solo mientras E5 responde.
        """
        limite = medida["momento"].timestamp() + self.espera_id
        while True:
            try:
                fruta = self.cliente.buscar_fruta_pendiente(self.asignadas)
            except requests.exceptions.RequestException as e:
                self._anotar(situacion="esperando E5",
                             ultimo_error=f"Sin conexión con E5 ({type(e).__name__}); la naranja espera en la cola")
                limite = max(limite, time.time() + self.espera_id)
                time.sleep(self.espera)
                continue
            if fruta is not None:
                self.asignadas.add(fruta[1])
                return fruta
            if time.time() > limite:
                return None
            self._anotar(situacion="esperando E1")
            time.sleep(self.espera)

    def _enviar_una(self, medida):
        # 1. Averiguar qué mandarina es (id_fruta que asignó E1)
        try:
            fruta = self._buscar_id(medida)
        finally:
            with self.candado:
                self.sin_id -= 1
        if fruta is None:
            texto = "en revisión" if medida["calibre"] == "revision" else \
                f"{medida['calibre']} de {medida['diametro_mm']:.1f} mm"
            self._anotar(errores=1, situacion="esperando E1", ultimo_error=(
                f"No hay ninguna mandarina buena pendiente (registrada por E1 y con calidad alta o media de E2): no se envió a E5 la naranja {texto}"))
            return
        id_lote, id_fruta = fruta
        if medida["calibre"] == "revision":
            self._anotar_exito(sin_medida=1)     # su id queda usado, sin medida en E5
            return

        # 2. Enviar, reintentando con el mismo mensaje si falla
        mensaje = crear_mensaje_e3(id_lote, id_fruta, medida["diametro_mm"], medida["calibre"], medida["momento"])
        espera = self.espera
        for _ in range(MAXIMO_INTENTOS):
            resultado, detalle = self.cliente.enviar(mensaje)
            if resultado == "ok":
                self._anotar_exito(enviados=1, ultimo_envio=mensaje)
                return
            if resultado == "rechazado":
                self._anotar(errores=1, situacion="error al enviar", ultimo_error=detalle)
                return
            self._anotar(reintentos=1, situacion="esperando E5", ultimo_error=detalle)
            time.sleep(espera)
            espera = min(espera * 2, ESPERA_MAXIMA)
        self._anotar(errores=1, situacion="error al enviar",
                     ultimo_error=f"No se pudo enviar {id_fruta} a E5 después de {MAXIMO_INTENTOS} intentos")
