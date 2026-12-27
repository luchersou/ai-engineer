"""Usa a abordagem ingenua como gerador: o retry funciona com qualquer uma."""

import pytest
from falsos import ClienteFalso, vaga_json
from pydantic import ValidationError

from extrator import ingenuo
from extrator.extrair import ExtracaoFalhou, extrair_com_retry
from extrator.llm import RespostaInutilizavel

RUIM = vaga_json(senioridade="estagiario")


def test_acertou_de_primeira_nao_repete():
    cliente = ClienteFalso(vaga_json())
    assert extrair_com_retry(cliente, "anuncio", ingenuo.gerar).tentativas == 1
    assert len(cliente.pedidos) == 1


def test_mostra_o_erro_ao_modelo_e_soma_tokens():
    cliente = ClienteFalso(RUIM, vaga_json())
    r = extrair_com_retry(cliente, "anuncio", ingenuo.gerar)
    assert r.vaga.senioridade == "pleno"
    assert (r.tentativas, r.tokens_entrada, r.tokens_saida) == (2, 200, 40)

    primeira, segunda = (p["messages"] for p in cliente.pedidos)
    assert segunda[0] == primeira[0]  # o anuncio original continua la
    assert [m["role"] for m in segunda] == ["user", "assistant", "user"]
    assert segunda[1]["content"][0].text == RUIM
    assert "senioridade" in segunda[2]["content"]


def test_desiste_no_limite():
    cliente = ClienteFalso(RUIM, RUIM, vaga_json())
    with pytest.raises(ExtracaoFalhou) as erro:
        extrair_com_retry(cliente, "anuncio", ingenuo.gerar, max_tentativas=2)
    assert len(cliente.pedidos) == 2
    assert isinstance(erro.value.__cause__, ValidationError)


def test_recusa_nao_e_repetida():
    cliente = ClienteFalso("", "", "", stop_reason="refusal")
    with pytest.raises(RespostaInutilizavel):
        extrair_com_retry(cliente, "anuncio", ingenuo.gerar)
    assert len(cliente.pedidos) == 1
