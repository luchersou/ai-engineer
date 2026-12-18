import numpy as np

from rag.ranking import top_k
from rag.tipos import Trecho

TRECHOS = [
    Trecho("antigo 1", "v1.md", "viagens", False),
    Trecho("antigo 2", "v1.md", "viagens", False),
    Trecho("atual", "v2.md", "viagens", True),
    Trecho("rh", "rh.md", "rh", True),
]
NOTAS = np.array([0.9, 0.8, 0.7, 0.1])


def textos(k, **filtro):
    return [t.texto for t in top_k(NOTAS, TRECHOS, k, filtro)]


def test_filtra_antes_de_cortar():
    # Filtrando depois do corte, os 2 melhores seriam antigos e o resultado viria vazio.
    assert textos(2, vigente=True) == ["atual", "rh"]


def test_todos_os_campos_precisam_bater():
    assert textos(4, vigente=True, area="viagens") == ["atual"]
    assert textos(4, area="juridico") == []


def test_nao_altera_as_notas_recebidas():
    textos(2, vigente=True)
    assert NOTAS.tolist() == [0.9, 0.8, 0.7, 0.1]
