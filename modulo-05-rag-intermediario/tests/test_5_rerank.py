from rag.ranking import reordenar
from rag.tipos import Trecho

TRECHOS = [Trecho("aa", "x"), Trecho("aaaa", "x"), Trecho("a", "x", secao="Titulo longo")]


def test_ordena_pela_nota_e_corta():
    recebido = []

    def pontuar(pergunta, textos):
        recebido.append((pergunta, textos))
        return [float(len(t)) for t in textos]

    achados = reordenar(pontuar, "oi", TRECHOS, k=2)
    assert achados == [TRECHOS[2], TRECHOS[1]]
    assert recebido == [("oi", ["aa", "aaaa", "Titulo longo\na"])]  # uma chamada, com a secao


def test_notas_negativas_e_empate():
    """Notas de reranker costumam ser negativas. No empate, mantem a ordem original."""
    assert reordenar(lambda p, ts: [-5.0, -1.0, -5.0], "oi", TRECHOS, k=3) == [TRECHOS[1], TRECHOS[0], TRECHOS[2]]


def test_sem_candidatos_nao_chama_o_modelo():
    def pontuar(*_):
        raise AssertionError("nao deveria chamar")

    assert reordenar(pontuar, "oi", [], k=4) == []
