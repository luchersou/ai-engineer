"""Precisa dos TODOs 3 e 4 prontos."""

from types import SimpleNamespace as NS

import pytest

from rag.geracao import NAO_SEI, SemResposta, responder
from rag.tipos import Trecho

TRECHOS = [Trecho("A", "a.md"), Trecho("B", "b.pdf", 7)]


class ClienteFalso:
    def __init__(self, texto="", stop_reason="end_turn"):
        self.pedidos = []
        self._r = NS(content=[NS(type="text", text=texto)], stop_reason=stop_reason,
                     usage=NS(input_tokens=50, output_tokens=5))
        self.messages = NS(create=self._create)

    def _create(self, **kwargs):
        self.pedidos.append(kwargs)
        return self._r


def test_pipeline_completo():
    buscas = []

    def buscar(pergunta, k):
        buscas.append((pergunta, k))
        return TRECHOS

    cliente = ClienteFalso("Pode, ate 130 [2]. Outra coisa [8].")
    r = responder(cliente, buscar, "Pode?", k=2)
    assert buscas == [("Pode?", 2)]
    mensagem = cliente.pedidos[0]["messages"][0]["content"]
    assert "b.pdf, p. 7" in mensagem and "Pode?" in mensagem
    assert r.texto.startswith("Pode, ate 130")
    assert r.fontes == {2: TRECHOS[1]}  # so a citada, com o numero que aparece no texto
    assert r.citacoes_invalidas == [8]
    assert (r.tokens_entrada, r.tokens_saida) == (50, 5)


def test_busca_vazia_nao_chama_o_modelo():
    cliente = ClienteFalso()
    assert responder(cliente, lambda p, k: [], "?").texto == NAO_SEI
    assert cliente.pedidos == []


def test_recusa_nao_vira_resposta():
    with pytest.raises(SemResposta):
        responder(ClienteFalso(stop_reason="refusal"), lambda p, k: TRECHOS, "?")
