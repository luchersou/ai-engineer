"""Ja passa: cobre o que veio implementado."""

from types import SimpleNamespace as NS

import pytest
from falsos import cliente_anthropic

from comparador.provedores import anthropic_api
from comparador.sampling import softmax


def test_anthropic_junta_texto_e_ignora_raciocinio():
    final = NS(
        content=[NS(type="thinking", thinking=""), NS(type="text", text="Ola mundo")],
        usage=NS(input_tokens=10, output_tokens=5),
        stop_reason="end_turn",
    )
    pedacos = []
    r = anthropic_api.gerar(cliente_anthropic(["Ola ", "mundo"], final), "oi", "m", pedacos.append)
    assert pedacos == ["Ola ", "mundo"]
    assert (r.texto, r.tokens_entrada, r.tokens_saida, r.motivo_parada) == ("Ola mundo", 10, 5, "end_turn")
    assert r.ttft_s is not None and r.ttft_s <= r.total_s


def test_softmax():
    logits = {"a": 2.0, "b": 1.0}
    assert sum(softmax(logits).values()) == pytest.approx(1)
    assert softmax(logits, 0.5)["a"] > softmax(logits, 1)["a"] > softmax(logits, 2)["a"]
    assert softmax(logits, 0) == {"a": 1.0, "b": 0.0}
