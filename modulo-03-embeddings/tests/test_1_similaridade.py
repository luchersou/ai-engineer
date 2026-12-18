import numpy as np
import pytest

from busca.similaridade import cosseno, distancia_euclidiana, normalizar, produto_escalar

A = np.array([3.0, 4.0])


@pytest.mark.parametrize("b, esperado", [
    ([6.0, 8.0], 1), ([-3.0, -4.0], -1), ([-4.0, 3.0], 0), ([4.0, 3.0], 0.96),
])
def test_cosseno(b, esperado):
    assert cosseno(A, np.array(b)) == pytest.approx(esperado)


def test_cosseno_com_vetor_zero():
    assert cosseno(A, np.zeros(2)) == 0.0


def test_distancia_euclidiana():
    assert distancia_euclidiana(np.zeros(2), A) == pytest.approx(5)
    assert distancia_euclidiana(A, A) == 0


def test_com_vetores_normalizados_as_tres_contam_a_mesma_historia():
    a, b = normalizar(np.array([1.0, 2.0, 3.0])), normalizar(np.array([3.0, 1.0, 2.0]))
    assert cosseno(a, b) == pytest.approx(produto_escalar(a, b))
    assert distancia_euclidiana(a, b) ** 2 == pytest.approx(2 - 2 * cosseno(a, b))
