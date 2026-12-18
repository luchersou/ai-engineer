from types import SimpleNamespace as NS

import pytest
from falsos import cliente_gemini

from comparador.provedores import gemini_api


def delta(t, tipo="text"):
    return NS(event_type="step.delta", delta=NS(type=tipo, text=t))


def fim(pensamento):
    uso = NS(total_input_tokens=7, total_output_tokens=10, total_thought_tokens=pensamento)
    return NS(event_type="interaction.completed", interaction=NS(status="completed", usage=uso))


def test_soma_raciocinio_na_saida_e_nao_mostra_na_tela():
    pedacos = []
    cliente = cliente_gemini([NS(event_type="interaction.created"), delta("hmm", "thought"),
                              delta("Ola "), delta("mundo"), fim(25)])
    r = gemini_api.gerar(cliente, "oi", "gem", pedacos.append)
    assert pedacos == ["Ola ", "mundo"]
    assert (r.provedor, r.texto, r.motivo_parada) == ("gemini", "Ola mundo", "completed")
    assert (r.tokens_entrada, r.tokens_saida) == (7, 35)
    assert r.ttft_s is not None


def test_sem_raciocinio_o_campo_vem_none():
    r = gemini_api.gerar(cliente_gemini([delta("Oi"), fim(None)]), "oi", "gem", lambda _: None)
    assert r.tokens_saida == 10


def test_stream_interrompido():
    with pytest.raises(RuntimeError) as erro:
        gemini_api.gerar(cliente_gemini([delta("Ol")]), "oi", "gem", lambda _: None)
    assert not isinstance(erro.value, NotImplementedError)
