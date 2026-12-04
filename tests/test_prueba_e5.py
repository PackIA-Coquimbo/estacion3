"""Pruebas del script de prueba de conexión con E5 (prueba_e5.py)."""
import simulador_web as sw
from prueba_e5 import enviar_prueba


def test_envia_mandarinas_de_prueba_con_el_contrato_v3(servidor_e5):
    sw.reiniciar_simulador(auto_e1=False)
    resultados = enviar_prueba(servidor_e5, "LOTE-SIM", desde=2, cantidad=3)
    assert [r[0] for r in resultados] == ["E3-0002", "E3-0003", "E3-0004"]
    assert all(r[1] == "ok" for r in resultados)
    recibidos = list(reversed(sw.estado_simulador()["estacion5"]["recibidos"]))
    assert [m["id_fruta"] for m in recibidos] == ["E3-0002", "E3-0003", "E3-0004"]
    assert {m["datos"]["tamano"] for m in recibidos} <= {"pequeno", "mediano", "grande"}


def test_avisa_si_e5_no_responde():
    resultados = enviar_prueba("http://127.0.0.1:9", "PRUEBA-E3", desde=2, cantidad=1)
    assert resultados[0][1] == "reintentar" and "sin conexión" in resultados[0][2]
