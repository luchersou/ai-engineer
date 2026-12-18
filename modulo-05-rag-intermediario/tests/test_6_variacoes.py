"""Precisa do TODO 4 (rrf) pronto."""

from rag.consulta import buscar_com_variacoes
from rag.tipos import Trecho

A, B, C = (Trecho(t, "x") for t in "ABC")
BASE = {"original": [A, B], "variacao 1": [B, C], "variacao 2": [B, A]}


def test_busca_com_todas_e_funde():
    buscas = []

    def buscar(texto, k):
        buscas.append((texto, k))
        return BASE[texto][:k]

    achados = buscar_com_variacoes(buscar, "original", ["variacao 1", "variacao 2", "original"], k=2)
    assert achados == [B, A]
    assert sorted(buscas) == [("original", 2), ("variacao 1", 2), ("variacao 2", 2)]


def test_sem_variacoes_e_a_busca_normal():
    assert buscar_com_variacoes(lambda t, k: BASE[t][:k], "original", [], k=2) == [A, B]
