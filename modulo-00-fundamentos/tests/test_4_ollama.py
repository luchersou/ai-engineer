from types import SimpleNamespace as NS

from falsos import cliente_ollama

from comparador.provedores import ollama_local


def parte(texto, done=False):
    return NS(message=NS(content=texto), done=done, done_reason="stop" if done else None,
              prompt_eval_count=12 if done else None, eval_count=4 if done else None)


def test_junta_as_partes():
    pedacos = []
    r = ollama_local.gerar(cliente_ollama([parte(None), parte("Ola "), parte("mundo"), parte("", True)]),
                           "oi", "llama", pedacos.append)
    assert "".join(pedacos) == r.texto == "Ola mundo"
    assert (r.tokens_entrada, r.tokens_saida, r.motivo_parada) == (12, 4, "stop")
    assert r.ttft_s is not None


def test_texto_vazio_nao_conta_como_primeiro_token():
    r = ollama_local.gerar(cliente_ollama([parte(""), parte("", True)]), "oi", "llama", lambda _: None)
    assert r.ttft_s is None
