"""Ja passa: leitores, tokenizador, chunking semantico e as chamadas ao modelo."""

from types import SimpleNamespace as NS

import numpy as np

from rag.chunking import chunk_semantico
from rag.consulta import gerar_variacoes, reescrever
from rag.leitores import ler_documentos
from rag.lexica import tokenizar
from rag.llm import NAO_SEI, responder
from rag.ranking import top_k
from rag.tipos import Trecho


class ClienteFalso:
    def __init__(self, texto):
        self.pedidos = []
        self._texto = texto
        self.messages = NS(create=self._create)

    def _create(self, **kwargs):
        self.pedidos.append(kwargs)
        return NS(content=[NS(type="text", text=self._texto)], stop_reason="end_turn",
                  usage=NS(input_tokens=1, output_tokens=1))


def test_leitores_recuperam_titulos_e_metadados():
    docs = {d.arquivo: d for d in ler_documentos()}
    assert "## 3. Hospedagem" in docs["manual-viagens.pdf"].markdown
    assert "## Família" in docs["beneficios.html"].markdown
    assert docs["manual-viagens-2023.md"].vigente is False
    assert "console.log" not in docs["beneficios.html"].markdown


def test_tokenizar():
    assert tokenizar("O auxílio-creche é RN-5204") == ["auxilio-creche", "auxilio", "creche", "rn-5204", "rn", "5204"]


def test_chunk_semantico_corta_quando_o_assunto_muda():
    vetor = {"G": [1, 0], "C": [0, 1]}  # frases sobre Gatos e sobre Carros
    embutir = lambda frases: np.array([vetor[f[0]] for f in frases], dtype=float)  # noqa: E731
    assert chunk_semantico("G um. G dois. C um. C dois.", embutir) == ["G um. G dois.", "C um. C dois."]


def test_top_k_sem_filtro():
    trechos = [Trecho(t, "x") for t in "abc"]
    assert [t.texto for t in top_k(np.array([0.1, 0.9, -np.inf]), trechos, 3)] == ["b", "a"]


def test_reescrever_so_chama_o_modelo_se_houver_conversa():
    cliente = ClienteFalso("Qual o limite de hotel em Recife?")
    assert reescrever(cliente, [], "oi") == "oi" and cliente.pedidos == []
    assert "Recife" in reescrever(cliente, [("limite de hotel em SP?", "R$ 480")], "e em Recife?")
    assert "R$ 480" in cliente.pedidos[0]["messages"][0]["content"]


def test_variacoes_vem_de_json():
    assert gerar_variacoes(ClienteFalso('{"perguntas": ["a", "b", "c", "d"]}'), "x", n=3) == ["a", "b", "c"]


def test_responder():
    trechos = [Trecho("A", "a.md", secao="S"), Trecho("B", "b.md")]
    r = responder(ClienteFalso("Sim [1]. Nao [9]."), "?", trechos)
    assert r.fontes == {1: trechos[0]} and r.citacoes_invalidas == [9]
    assert responder(ClienteFalso(""), "?", []).texto == NAO_SEI
