"""TODO 2: checar_vazamento."""

import pytest
from falsos import pergunta

from ajuste.corpus import carregar_teste, carregar_treino
from ajuste.dados import checar_vazamento


def test_exemplo_da_docstring():
    treino = [pergunta("Qual a multa da Autopeças Sul?", "x", id="t1")]
    teste = [pergunta("Qual a multa por atraso da Autopeças Sul?", "x", id="g1")]
    assert checar_vazamento(treino, teste) == [("t1", "g1", pytest.approx(0.75))]


def test_ignora_acento_caixa_e_palavras_vazias():
    treino = [pergunta("PRAZO de PAGAMENTO da farmacia", "x", id="t1")]
    teste = [pergunta("Qual o prazo do pagamento da Farmácia?", "x", id="g1")]
    assert checar_vazamento(treino, teste)[0][2] == pytest.approx(1.0)


def test_limite_e_ordem():
    treino = [pergunta("multa contrato sul", "x", id="t1"), pergunta("multa contrato sul norte", "x", id="t2")]
    teste = [pergunta("multa contrato sul", "x", id="g1"), pergunta("ferias", "x", id="g2")]
    assert [a[:2] for a in checar_vazamento(treino, teste)] == [("t1", "g1"), ("t2", "g1")]
    assert checar_vazamento(treino, teste, limite=0.9) == [("t1", "g1", pytest.approx(1.0))]


def test_pergunta_so_com_palavras_vazias_nao_quebra():
    assert checar_vazamento([pergunta("qual o", "x", id="t1")], [pergunta("como", "x", id="g1")]) == []


def test_o_treino_de_verdade_nao_vaza():
    assert checar_vazamento(carregar_treino(), carregar_teste()) == []


def test_pega_parafrase_plantada():
    teste = carregar_teste()
    original = next(p for p in teste if p.id == "contrato-1")
    plantada = pergunta("Em quantos dias a Farmácias Vida paga as faturas?", "x", id="plantada")
    achados = checar_vazamento(carregar_treino() + [plantada], teste)
    assert ("plantada", original.id) in [a[:2] for a in achados]
