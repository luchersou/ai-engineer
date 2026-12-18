import pytest

from evals.metricas import rank_reciproco, recall_em_k


def test_recall_conta_cada_evidencia_uma_vez():
    achadas = [{"a"}, {"a", "b"}, {"c"}]
    assert recall_em_k(achadas, total=3, k=2) == pytest.approx(2 / 3)
    assert recall_em_k(achadas, total=3, k=3) == 1.0


def test_recall_so_olha_os_k_primeiros():
    assert recall_em_k([set(), set(), {"a"}], total=1, k=2) == 0.0
    assert recall_em_k([set(), set(), {"a"}], total=1, k=10) == 1.0  # k maior que a lista


def test_recall_lista_vazia():
    assert recall_em_k([], total=2, k=4) == 0.0


def test_rank_reciproco():
    assert rank_reciproco([True]) == 1.0
    assert rank_reciproco([False, True, True]) == 0.5
    assert rank_reciproco([False, False, False, True]) == 0.25
    assert rank_reciproco([False, False]) == 0.0
    assert rank_reciproco([]) == 0.0
