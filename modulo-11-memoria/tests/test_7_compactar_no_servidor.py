"""O experimento da compactacao no servidor, com os tipos de verdade do SDK e sem rede."""

import json
import sys
from pathlib import Path

import pytest
from anthropic.types.beta import BetaMessage
from falsos import ClienteFalso

sys.path.insert(0, str(Path(__file__).parents[1] / "experimentos"))
from compactar_no_servidor import compactou, custo_total, enviar  # noqa: E402


def mensagem(*blocos, iteracoes=None):
    return BetaMessage.model_validate({
        "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
        "stop_reason": "end_turn", "stop_sequence": None, "content": list(blocos),
        "usage": {"input_tokens": 1000, "output_tokens": 100, "iterations": iteracoes},
    })


TEXTO = {"type": "text", "text": "ok"}
RESUMO = {"type": "compaction", "content": "Marina, de Recife"}


def test_a_resposta_inteira_volta_na_proxima_requisicao():
    cliente = ClienteFalso(mensagem(RESUMO, TEXTO), mensagem(TEXTO))
    historico = []
    assert compactou(enviar(cliente, historico, "um"))
    json.dumps(historico)  # da para gravar no SQLite
    enviar(cliente, historico, "dois")
    enviadas = cliente.chamadas[1][1]["messages"]
    assert enviadas[1]["content"][0] == RESUMO  # sem ele, a API resumiria tudo de novo
    assert [m["role"] for m in enviadas] == ["user", "assistant", "user"]


def test_compactacao_que_falhou_volta_igual_mas_nao_conta():
    falhou = {"type": "compaction", "content": None}
    historico = []
    assert not compactou(enviar(ClienteFalso(mensagem(falhou, TEXTO)), historico, "um"))
    assert historico[1]["content"][0] == falhou


def test_se_a_chamada_falha_o_historico_nao_muda():
    historico = []
    with pytest.raises(IndexError):  # roteiro vazio: a "API" caiu
        enviar(ClienteFalso(), historico, "um")
    assert historico == []


def test_o_resumo_entra_no_custo():
    iteracao = {
        "type": "compaction", "input_tokens": 50_000, "output_tokens": 1000,
        "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0, "cache_creation": None,
    }
    sem, com = mensagem(TEXTO), mensagem(TEXTO, iteracoes=[iteracao])
    assert custo_total("claude-opus-5-5", com.usage) - custo_total("claude-opus-5-5", sem.usage) == pytest.approx(0.22)
