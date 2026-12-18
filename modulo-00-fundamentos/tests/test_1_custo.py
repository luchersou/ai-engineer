import pytest

from comparador.custo import calcular_custo


def test_entrada_e_saida_tem_precos_diferentes():
    assert calcular_custo("claude-opus-5-5", 1_000_000, 0) == pytest.approx(4.00)
    assert calcular_custo("claude-opus-5-5", 0, 1_000_000) == pytest.approx(20.00)


def test_chamada_pequena():
    assert calcular_custo("gpt-6-luna", 1000, 500) == pytest.approx(0.00035)


def test_modelo_desconhecido_nao_e_gratis():
    assert calcular_custo("modelo-que-nao-existe", 10, 10) is None
