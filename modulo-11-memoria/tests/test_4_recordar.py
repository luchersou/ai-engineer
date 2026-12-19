"""TODO 4: recordar so o que tem a ver."""

import numpy as np
from falsos import EmbedderFalso

from chatbot.longo import Memoria

VETORES = {
    "Usa a VPN de casa as sextas": [1, 0, 0, 0, 0],
    "Esta organizando o inventario de janeiro": [0, 1, 0, 0, 0],
    "Prefere respostas em topicos": [0.2, 0.2, 0.9, 0, 0],
    "Toma cafe sem acucar": [0, 0, 0, 1, 0],
    # consultas
    "a VPN caiu de novo": [0.9, 0, 0.3, 0.1, 0],
    "quando fecha o inventario?": [0.1, 0.9, 0.3, 0, 0],
    "qual o horario do refeitorio?": [0, 0, 0.1, 0.2, 1],  # quase nada a ver com nenhuma
}


def memoria(tmp_path, usuario="ana"):
    m = Memoria(tmp_path / "m.sqlite", EmbedderFalso(VETORES))
    for texto in list(VETORES)[:4]:
        m._inserir(usuario, texto, m._embedder.documentos([texto])[0])  # direto, sem depender do TODO 3
    return m


def test_traz_a_mais_parecida_primeiro(tmp_path):
    m = memoria(tmp_path)
    assert m.recordar("ana", "a VPN caiu de novo", k=2) == ["Usa a VPN de casa as sextas", "Prefere respostas em topicos"]
    assert m._embedder.consultas == ["a VPN caiu de novo"]  # consulta(), nao documentos()


def test_respeita_k(tmp_path):
    assert len(memoria(tmp_path).recordar("ana", "quando fecha o inventario?", k=1)) == 1


def test_nada_relevante_e_nada(tmp_path):
    # Melhor zero lembrancas do que "toma cafe sem acucar" numa pergunta sobre o refeitorio.
    assert memoria(tmp_path).recordar("ana", "qual o horario do refeitorio?", minimo=0.5) == []


def test_so_as_do_proprio_usuario(tmp_path):
    m = memoria(tmp_path, usuario="ana")
    assert m.recordar("bia", "a VPN caiu de novo") == []


def test_notas_ordenadas_de_verdade(tmp_path):
    m = memoria(tmp_path)
    lembradas = m.recordar("ana", "quando fecha o inventario?", k=4, minimo=0.0)
    consulta = m._embedder.consulta("quando fecha o inventario?")
    notas = [float(m._embedder.vetores[t] @ consulta) for t in lembradas]
    assert notas == sorted(notas, reverse=True) and len(lembradas) == 4
    assert np.isclose(notas[0], max(notas))
