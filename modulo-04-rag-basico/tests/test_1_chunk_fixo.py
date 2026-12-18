import pytest

from rag.chunking import chunk_fixo


def test_janela_com_sobreposicao():
    assert chunk_fixo("abcdefghij", tamanho=4, sobreposicao=1) == ["abcd", "defg", "ghij"]


def test_sem_sobreposicao():
    assert chunk_fixo("abcdefghij", tamanho=4, sobreposicao=0) == ["abcd", "efgh", "ij"]


def test_ultimo_chunk_nao_e_so_repeticao():
    assert chunk_fixo("abcdef", tamanho=4, sobreposicao=2) == ["abcd", "cdef"]


def test_texto_curto_e_vazio():
    assert chunk_fixo("abc", tamanho=4, sobreposicao=1) == ["abc"]
    assert chunk_fixo("", tamanho=4, sobreposicao=1) == []


@pytest.mark.parametrize("sobreposicao", [4, 5])
def test_sobreposicao_que_travaria_o_loop(sobreposicao):
    with pytest.raises(ValueError):
        chunk_fixo("abcdefghij", tamanho=4, sobreposicao=sobreposicao)
