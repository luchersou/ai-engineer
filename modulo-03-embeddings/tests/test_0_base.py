"""O basico: normalizacao, base de textos e insercao no banco. O teste do banco precisa do Docker."""

import numpy as np
import pytest

from busca import banco
from busca.cli import carregar_textos
from busca.memoria import IndiceMemoria
from busca.similaridade import normalizar, produto_escalar


def test_normalizar_vetor_e_matriz():
    assert normalizar(np.array([3.0, 4.0])) == pytest.approx([0.6, 0.8])
    m = normalizar(np.array([[3.0, 4.0], [0.0, 0.0]]))
    assert np.linalg.norm(m, axis=1) == pytest.approx([1, 0])


def test_produto_escalar():
    assert produto_escalar(np.array([1.0, 2.0]), np.array([3.0, 4.0])) == 11


def test_base_de_textos():
    textos = carregar_textos()
    assert len(textos) > 20 and all(textos)


def test_indice_exige_um_vetor_por_texto():
    with pytest.raises(ValueError):
        IndiceMemoria(["a", "b"], np.eye(3))


def test_tabela_e_insercao(conexao, tabela):
    banco.recriar_tabela(conexao, tabela, 3)
    banco.inserir(conexao, tabela, ["a", "b"], np.eye(3, dtype=np.float32)[:2])
    linhas = conexao.execute(
        banco.SQL("SELECT texto, vetor::text FROM {} ORDER BY id").format(banco.Identifier(tabela))
    ).fetchall()
    assert linhas == [("a", "[1,0,0]"), ("b", "[0,1,0]")]
