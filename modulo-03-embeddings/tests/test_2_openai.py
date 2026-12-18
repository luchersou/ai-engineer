from types import SimpleNamespace as NS

import numpy as np

from busca.embedders import EmbedderOpenAI


class ClienteFalso:
    """Devolve os itens fora de ordem, de proposito. O vetor guarda o tamanho do texto."""

    def __init__(self):
        self.chamadas = []
        self.embeddings = NS(create=self._create)

    def _create(self, *, model, input, **_):
        self.chamadas.append((model, input))
        itens = [NS(index=i, embedding=[float(len(t)), 0.0]) for i, t in enumerate(input)]
        return NS(data=itens[::-1])


def test_uma_chamada_para_todos_na_ordem_certa():
    cliente = ClienteFalso()
    vetores = EmbedderOpenAI(cliente).documentos(["a", "bb", "ccc"])
    assert cliente.chamadas == [("text-embedding-3-small", ["a", "bb", "ccc"])]
    assert vetores[:, 0].tolist() == [1, 2, 3]
    assert vetores.dtype == np.float32


def test_consulta_devolve_um_vetor():
    assert EmbedderOpenAI(ClienteFalso()).consulta("abcd").tolist() == [4, 0]
