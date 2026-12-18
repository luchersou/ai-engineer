"""Precisa do TODO 2 pronto, porque o loop executa tools de verdade."""

import pytest
from falsos import ClienteFalso, pede, resposta, texto, tool

from agente.loop import AgenteParou, LimiteDePassos, rodar_agente

TOOLS = {"dobro": tool("dobro", lambda x: x * 2)}


def test_sem_tool_termina_em_um_passo():
    r = rodar_agente(ClienteFalso(resposta(texto("oi!"))), "oi", TOOLS)
    assert (r.texto, r.passos) == ("oi!", 1)


def test_chama_executa_e_devolve():
    pedido = resposta(texto("Vou calcular."), pede("id1", "dobro", x=21))
    cliente = ClienteFalso(pedido, resposta(texto("42")))
    r = rodar_agente(cliente, "dobro de 21?", TOOLS)

    assert (r.texto, r.passos, r.tokens_entrada, r.tokens_saida) == ("42", 2, 200, 20)
    pergunta, assistente, resultado = cliente.pedidos[1]["messages"]
    assert pergunta == {"role": "user", "content": "dobro de 21?"}
    assert assistente["role"] == "assistant"
    assert [b.type for b in assistente["content"]] == ["text", "tool_use"]  # content inteiro
    assert resultado["role"] == "user"
    assert resultado["content"] == [
        {"type": "tool_result", "tool_use_id": "id1", "content": "42", "is_error": False}
    ]


def test_tools_paralelas_voltam_em_uma_mensagem_so():
    cliente = ClienteFalso(
        resposta(pede("a", "dobro", x=1), pede("b", "dobro", x=2)), resposta(texto("2 e 4"))
    )
    rodar_agente(cliente, "?", TOOLS)
    mensagens = cliente.pedidos[1]["messages"]
    assert len(mensagens) == 3
    assert [(b["tool_use_id"], b["content"]) for b in mensagens[2]["content"]] == [("a", "2"), ("b", "4")]


def test_erro_volta_ao_modelo_e_o_agente_continua():
    cliente = ClienteFalso(
        resposta(pede("a", "triplo", x=1)), resposta(pede("b", "dobro", x=1)), resposta(texto("ok"))
    )
    r = rodar_agente(cliente, "?", TOOLS)
    assert (r.texto, r.passos) == ("ok", 3)
    assert cliente.pedidos[1]["messages"][2]["content"][0]["is_error"] is True


@pytest.mark.parametrize("motivo", ["max_tokens", "refusal"])
def test_resposta_cortada_ou_recusada_nao_executa_nada(motivo):
    executadas = []
    tools = {"apagar": tool("apagar", executadas.append)}
    with pytest.raises(AgenteParou, match=motivo):
        rodar_agente(ClienteFalso(resposta(pede("a", "apagar", x=1), stop=motivo)), "?", tools)
    assert executadas == []


def test_limite_de_passos():
    cliente = ClienteFalso(*[resposta(pede(str(i), "dobro", x=i)) for i in range(5)])
    with pytest.raises(LimiteDePassos):
        rodar_agente(cliente, "?", TOOLS, max_passos=3)
    assert len(cliente.pedidos) == 3
