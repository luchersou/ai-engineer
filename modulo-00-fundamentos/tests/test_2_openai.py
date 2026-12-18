from types import SimpleNamespace as NS

import pytest
from falsos import cliente_openai

from comparador.provedores import openai_api


def delta(t):
    return NS(type="response.output_text.delta", delta=t)


def fim(tipo="completed"):
    return NS(type=f"response.{tipo}", response=NS(status=tipo, usage=NS(input_tokens=7, output_tokens=30)))


def test_resposta_completa():
    pedacos = []
    cliente = cliente_openai([NS(type="response.created"), delta("Ola "), delta("mundo"), fim()])
    r = openai_api.gerar(cliente, "oi", "gpt", pedacos.append)
    assert pedacos == ["Ola ", "mundo"]
    assert (r.provedor, r.modelo, r.texto) == ("openai", "gpt", "Ola mundo")
    assert (r.tokens_entrada, r.tokens_saida, r.motivo_parada) == (7, 30, "completed")
    assert r.ttft_s is not None
    assert cliente.responses.create.kwargs["stream"] is True


def test_resposta_cortada_ainda_tem_tokens():
    r = openai_api.gerar(cliente_openai([delta("Ol"), fim("incomplete")]), "oi", "gpt", lambda _: None)
    assert (r.tokens_saida, r.motivo_parada) == (30, "incomplete")


@pytest.mark.parametrize("eventos", [
    [delta("Ol"), NS(type="response.failed", response=NS(error=NS(message="x")))],
    [NS(type="error", message="x")],
    [delta("Ol")],  # conexao caiu
])
def test_falha_nao_vira_resposta(eventos):
    with pytest.raises(RuntimeError) as erro:
        openai_api.gerar(cliente_openai(eventos), "oi", "gpt", lambda _: None)
    # NotImplementedError e filho de RuntimeError; sem isto o TODO vazio passaria.
    assert not isinstance(erro.value, NotImplementedError)
