import pytest

from rag.geracao import conferir_citacoes


@pytest.mark.parametrize("texto, esperado", [
    ("Sim [2]. Nao [1].", ([2, 1], [])),
    ("Pode [1][3].", ([1, 3], [])),
    ("Pode [1, 3].", ([1, 3], [])),
    ("Sim [1]. De novo [1].", ([1], [])),
    ("Sim [1]. Inventada [9] e [0].", ([1], [9, 0])),
    ("Custa R$ 130 em 2 dias.", ([], [])),
    ("Veja [anexo] e [].", ([], [])),
])
def test_conferir(texto, esperado):
    assert conferir_citacoes(texto, total=3) == esperado
