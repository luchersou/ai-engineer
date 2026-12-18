import math

import pytest

from rag.lexica import BM25


def test_valor_calculado_a_mao():
    # N=2, n=1, f=1; os dois documentos tem 2 palavras, entao o termo do tamanho vale 1.
    notas = BM25(["gato preto", "casa azul"]).pontuar("gato")
    assert notas.tolist() == pytest.approx([math.log(2), 0])


def test_palavra_rara_vale_mais():
    b = BM25(["empresa gato", "empresa casa", "empresa carro"])
    notas = b.pontuar("empresa gato")
    assert notas[0] > notas[1] > 0
    assert b.pontuar("gato")[0] > 3 * b.pontuar("empresa")[0]


def test_repeticao_satura():
    b = BM25(["gato casa casa casa", "gato gato gato gato", "carro azul preto novo"])
    uma, quatro, _ = b.pontuar("gato")
    assert uma < quatro < 4 * uma


def test_documento_longo_leva_desconto():
    curto, longo = BM25(["gato preto", "gato " + "palavra " * 30]).pontuar("gato")
    assert curto > longo


def test_palavra_repetida_na_consulta_conta_uma_vez():
    b = BM25(["gato preto", "casa azul"])
    assert b.pontuar("gato gato").tolist() == b.pontuar("gato").tolist()


def test_nada_em_comum():
    assert BM25(["gato", "casa"]).pontuar("foguete").tolist() == [0, 0]
