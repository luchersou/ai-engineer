import numpy as np
import pytest

from busca.memoria import Achado, IndiceMemoria

INDICE = IndiceMemoria(["leste", "norte", "nordeste"], np.array([[1.0, 0.0], [0.0, 1.0], [0.6, 0.8]]))
CONSULTA = np.array([0.0, 1.0])


def test_mais_parecido_primeiro():
    achados = INDICE.buscar(CONSULTA, k=2)
    assert all(isinstance(a, Achado) for a in achados)
    assert [a.texto for a in achados] == ["norte", "nordeste"]
    assert [a.similaridade for a in achados] == pytest.approx([1.0, 0.8])


def test_k_maior_que_a_base():
    assert len(INDICE.buscar(CONSULTA, k=10)) == 3
