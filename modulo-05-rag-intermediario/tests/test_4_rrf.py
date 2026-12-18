from rag.ranking import rrf
from rag.tipos import Trecho

A, B, C, D = (Trecho(t, "x") for t in "ABCD")


def test_quem_aparece_nas_duas_listas_sobe():
    # B: 1/62 + 1/61.  A: so 1/61.  C: so 1/62.
    assert rrf([[A, B], [B, C]]) == [B, A, C]


def test_sem_repeticao():
    assert sorted(t.texto for t in rrf([[A, B, C], [C, B, A, D]])) == ["A", "B", "C", "D"]


def test_k_controla_o_peso_do_primeiro_lugar():
    # B e o 1o de uma lista; D e o 3o nas duas.
    listas = [[B, A, D], [C, A, D]]
    assert rrf(listas, k=60).index(D) < rrf(listas, k=60).index(B)
    assert rrf(listas, k=0).index(D) > rrf(listas, k=0).index(B)


def test_listas_vazias():
    assert rrf([]) == []
    assert rrf([[], [A]]) == [A]
