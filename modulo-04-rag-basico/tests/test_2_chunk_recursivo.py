from pathlib import Path

import pytest

from rag.chunking import chunk_recursivo
from rag.leitores import ler_pasta


def test_corta_entre_paragrafos():
    assert chunk_recursivo("aaaa\n\nbbbb\n\ncccc", tamanho=7) == ["aaaa\n\n", "bbbb\n\n", "cccc"]


def test_junta_vizinhos_que_cabem():
    assert chunk_recursivo("aa\n\nbb\n\ncccccc", tamanho=8) == ["aa\n\nbb\n\n", "cccccc"]


def test_paragrafo_grande_desce_para_o_proximo_separador():
    assert chunk_recursivo("Oi\n\nUm dois. Tres quatro.", tamanho=12) == ["Oi\n\n", "Um dois. ", "Tres quatro."]


def test_palavra_gigante_tem_corte_seco():
    assert chunk_recursivo("abcdefghij", tamanho=4) == ["abcd", "efgh", "ij"]


def test_texto_vazio():
    assert chunk_recursivo("", tamanho=10) == []


@pytest.mark.parametrize("tamanho", [30, 200, 400])
def test_nos_documentos_de_verdade_nada_se_perde(tamanho):
    for p in ler_pasta(Path(__file__).parents[1] / "documentos"):
        chunks = chunk_recursivo(p.texto, tamanho)
        assert "".join(chunks) == p.texto
        assert all(0 < len(c) <= tamanho for c in chunks)
