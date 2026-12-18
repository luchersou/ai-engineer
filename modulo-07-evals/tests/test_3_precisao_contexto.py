import pytest

from evals.metricas import precisao_de_contexto


def test_exemplos_do_ragas():
    assert precisao_de_contexto([True, False, True]) == pytest.approx((1 + 2 / 3) / 2)
    assert precisao_de_contexto([False, True]) == 0.5


def test_lixo_no_fim_nao_pesa():
    assert precisao_de_contexto([True, True, False, False]) == 1.0


def test_lixo_no_comeco_pesa():
    assert precisao_de_contexto([False, False, True]) == pytest.approx(1 / 3)


def test_nada_util():
    assert precisao_de_contexto([False, False]) == 0.0
    assert precisao_de_contexto([]) == 0.0
