"""Precisa do Postgres: docker compose up -d --wait"""

import numpy as np
import pytest

from busca import banco

TEXTOS = ["leste", "norte", "nordeste"]
VETORES = np.array([[1.0, 0.0], [0.0, 1.0], [0.6, 0.8]], dtype=np.float32)


def test_mais_parecido_primeiro(conexao, tabela):
    banco.recriar_tabela(conexao, tabela, 2)
    banco.inserir(conexao, tabela, TEXTOS, VETORES)
    achados = banco.buscar(conexao, tabela, np.array([0.0, 1.0], dtype=np.float32), k=2)
    assert [a.texto for a in achados] == ["norte", "nordeste"]
    assert [a.similaridade for a in achados] == pytest.approx([1.0, 0.8])


def test_usa_cosseno_e_nao_tamanho(conexao, tabela):
    """Na distancia euclidiana, 'perto' ganharia; no cosseno ganha a mesma direcao."""
    banco.recriar_tabela(conexao, tabela, 2)
    banco.inserir(conexao, tabela, ["longe, mesma direcao", "perto, outra direcao"],
                  np.array([[0.0, 50.0], [0.7, 0.7]], dtype=np.float32))
    achados = banco.buscar(conexao, tabela, np.array([0.0, 1.0], dtype=np.float32), k=1)
    assert achados[0].texto == "longe, mesma direcao"
