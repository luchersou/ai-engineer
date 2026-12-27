"""Pesquisa em paralelo com Send."""

import threading
import time

from agente_pesquisa.paralelo import MAX_PARTES, montar_pesquisa_paralela


def juntar(pergunta, achados):
    return " | ".join(f"{a['pergunta']}={a['texto']}" for a in achados)


def test_uma_busca_por_parte_e_a_ordem_do_plano():
    def buscar(p):
        time.sleep({"a": 0.05, "b": 0.02, "c": 0}[p])  # terminam ao contrario
        return p.upper()

    grafo = montar_pesquisa_paralela(lambda _: ["a", "b", "c"], buscar, juntar)
    assert grafo.invoke({"pergunta": "?"})["resposta"] == "a=A | b=B | c=C"


def test_os_ramos_rodam_ao_mesmo_tempo():
    # A barreira so abre com 3 threads dentro dela: em sequencia, estouraria o tempo.
    barreira = threading.Barrier(3, timeout=5)
    grafo = montar_pesquisa_paralela(lambda _: ["a", "b", "c"], lambda p: str(barreira.wait() >= 0), juntar)
    assert grafo.invoke({"pergunta": "?"})["resposta"] == "a=True | b=True | c=True"


def test_um_ramo_que_falha_nao_derruba_os_outros():
    def buscar(p):
        if p == "b":
            raise RuntimeError("fora do ar")
        return "ok"

    grafo = montar_pesquisa_paralela(lambda _: ["a", "b"], buscar, juntar)
    assert grafo.invoke({"pergunta": "?"})["resposta"] == "a=ok | b=Erro: fora do ar"


def test_plano_vazio_repetido_ou_enorme():
    def partes(plano):
        return montar_pesquisa_paralela(lambda _: plano, lambda p: "", juntar).invoke({"pergunta": "tudo"})["partes"]

    assert partes([]) == ["tudo"]
    assert partes(["a", "a", "b"]) == ["a", "b"]
    assert len(partes([str(i) for i in range(40)])) == MAX_PARTES
