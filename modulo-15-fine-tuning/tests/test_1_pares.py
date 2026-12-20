"""TODO 1: montar_pares."""

import pytest
from falsos import pergunta, trecho

from ajuste.corpus import carregar_treino, trechos
from ajuste.dados import montar_pares
from ajuste.instrucoes import NAO_SEI, montar_dataset

TRECHOS = [
    trecho("Multa de 5% por dia de atraso na entrega.", "c1.md", "Contrato 1 > Multas"),
    trecho("Multa de 2% por dia de atraso na entrega.", "c2.md", "Contrato 2 > Multas"),
    trecho("Ferias de 30 dias por ano.", "rh.md", "Beneficios"),
    trecho("O atraso na entrega gera multa de 5% ao dia.", "resumo.md", "Resumo"),
]


def test_positivo_e_o_trecho_com_a_evidencia():
    [par] = montar_pares([pergunta("Qual a multa do contrato 2?", "Multa de 2%")], TRECHOS)
    assert par.consulta == "Qual a multa do contrato 2?"
    assert par.positivo == "Contrato 2 > Multas\nMulta de 2% por dia de atraso na entrega."


def test_negativo_e_o_mais_parecido_pelo_bm25_que_nao_responde():
    [par] = montar_pares([pergunta("multa por atraso na entrega", "Multa de 2%")], TRECHOS)
    assert par.negativo.startswith(("Contrato 1", "Resumo"))  # mesmas palavras, outra resposta
    assert "Ferias" not in par.negativo


def test_negativo_nunca_tem_a_evidencia():
    # "de 5%" esta em dois trechos; o positivo e o do resumo.md, mas o de c1.md tambem responde
    p = pergunta("multa de 5% atraso entrega", "de 5%", arquivo="resumo.md")
    [par] = montar_pares([p], TRECHOS)
    assert par.positivo.startswith("Resumo")
    assert "5%" not in par.negativo


def test_evidencia_em_nenhum_ou_em_dois_trechos_e_erro():
    with pytest.raises(ValueError, match="p1"):
        montar_pares([pergunta("?", "inexistente")], TRECHOS)
    with pytest.raises(ValueError, match="2"):
        montar_pares([pergunta("?", "por dia de atraso")], TRECHOS)


def test_o_dataset_de_verdade_e_valido():
    treino = carregar_treino()
    pares = montar_pares(treino, trechos())
    assert len(pares) == len(treino)
    assert all(p.positivo != p.negativo for p in pares)


def test_dataset_de_instrucao_usa_os_pares_e_tem_nao_sei_exemplos_de_nao_sei():
    exemplos = montar_dataset(carregar_treino(), trechos())
    respostas = [e["messages"][-1]["content"] for e in exemplos]
    assert respostas.count(NAO_SEI) == len(exemplos) // 2
