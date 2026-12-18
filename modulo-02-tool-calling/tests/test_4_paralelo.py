"""Precisa do TODO 2 pronto."""

import threading
import time

from falsos import pede, tool

from agente.execucao import responder_todas


def test_rodam_ao_mesmo_tempo():
    # A barreira so abre quando as duas chegam nela. Em serie, a primeira espera ate dar erro.
    barreira = threading.Barrier(2, timeout=2)

    def encontro(x):
        barreira.wait()
        return x

    resultados = responder_todas({"t": tool("t", encontro)}, [pede("a", "t", x=1), pede("b", "t", x=2)])
    assert [r["is_error"] for r in resultados] == [False, False]


def test_mantem_a_ordem_mesmo_se_a_primeira_demora():
    def lenta(x):
        time.sleep(0.2 if x == 1 else 0)
        return x

    resultados = responder_todas({"t": tool("t", lenta)}, [pede("a", "t", x=1), pede("b", "t", x=2)])
    assert [(r["tool_use_id"], r["content"]) for r in resultados] == [("a", "1"), ("b", "2")]
