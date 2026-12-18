import pytest

from comparador.sampling import aplicar_top_p

PROBS = {"c": 0.125, "a": 0.5, "b": 0.25, "d": 0.125}


def test_corta_e_renormaliza():
    assert aplicar_top_p(PROBS, 0.75) == pytest.approx({"a": 2 / 3, "b": 1 / 3})


def test_o_token_que_cruza_o_limite_entra():
    assert set(aplicar_top_p(PROBS, 0.6)) == {"a", "b"}


def test_extremos():
    assert aplicar_top_p(PROBS, 0.01) == {"a": 1.0}
    assert aplicar_top_p(PROBS, 1.0) == pytest.approx(PROBS)
