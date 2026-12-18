import pytest

from evals.metricas import ndcg_em_k


def test_relevante_no_topo_vale_1():
    assert ndcg_em_k([True, False, False], 3) == 1.0
    assert ndcg_em_k([True, True, False], 3) == 1.0


def test_cair_na_lista_custa():
    assert ndcg_em_k([False, True], 2) == pytest.approx(0.6309, abs=1e-4)
    assert ndcg_em_k([False, True, True], 3) == pytest.approx(0.6934, abs=1e-4)


def test_quanto_mais_baixo_pior():
    notas = [ndcg_em_k([False] * i + [True], 5) for i in range(5)]
    assert notas == sorted(notas, reverse=True)


def test_so_conta_os_k_primeiros():
    assert ndcg_em_k([False, False, True], 2) == 0.0
    assert ndcg_em_k([True, False, True], 1) == 1.0


def test_sem_relevante():
    assert ndcg_em_k([False, False], 2) == 0.0
    assert ndcg_em_k([], 4) == 0.0
