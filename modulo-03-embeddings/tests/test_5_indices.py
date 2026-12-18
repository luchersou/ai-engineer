"""Precisa do Postgres: docker compose up -d --wait"""

import numpy as np
import pytest

from busca import banco
from busca.similaridade import normalizar


@pytest.fixture
def cheia(conexao, tabela):
    vetores = normalizar(np.random.default_rng(0).normal(size=(3000, 8))).astype(np.float32)
    banco.recriar_tabela(conexao, tabela, 8)
    banco.inserir(conexao, tabela, [str(i) for i in range(3000)], vetores)
    return tabela, vetores[0]


def definicoes(conexao, tabela):
    linhas = conexao.execute("SELECT indexdef FROM pg_indexes WHERE tablename = %s", (tabela,)).fetchall()
    return " ".join(d for (d,) in linhas)


@pytest.mark.parametrize("tipo", ["hnsw", "ivfflat"])
def test_indice_e_criado_e_usado(conexao, cheia, tipo):
    tabela, consulta = cheia
    assert "Seq Scan" in banco.plano(conexao, tabela, consulta)
    banco.criar_indice(conexao, tabela, tipo)
    assert f"USING {tipo}" in definicoes(conexao, tabela)
    # So aparece se a classe de operador combinar com o <=>.
    assert "Index Scan" in banco.plano(conexao, tabela, consulta)


def test_ivfflat_lists_segue_o_tamanho_da_tabela(conexao, cheia):
    banco.criar_indice(conexao, cheia[0], "ivfflat")
    assert "lists='3'" in definicoes(conexao, cheia[0])  # 3000 linhas / 1000


def test_tipo_desconhecido(conexao, cheia):
    with pytest.raises(ValueError):
        banco.criar_indice(conexao, cheia[0], "btree")
