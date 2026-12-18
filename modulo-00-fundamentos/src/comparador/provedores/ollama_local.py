"""Ollama: modelo rodando na sua maquina."""

import ollama

from ..tipos import MAX_TOKENS, AoReceberTexto, Cronometro, Resposta  # noqa: F401


def criar_cliente() -> ollama.Client:
    return ollama.Client()  # http://localhost:11434


def gerar(cliente, pergunta: str, modelo: str, ao_texto: AoReceberTexto) -> Resposta:
    """TODO 4: implemente.

    Chamada:
        stream = cliente.chat(
            model=..., messages=[{"role": "user", "content": pergunta}],
            options={"num_predict": MAX_TOKENS}, stream=True
        )

    Cada item tem `parte.message.content` (o texto, que pode vir vazio ou None).
    O ultimo tem `parte.done == True` e traz:
      .prompt_eval_count (entrada), .eval_count (saida), .done_reason

    Nao conte texto vazio como primeiro token: isso falsearia o TTFT.
    """
    raise NotImplementedError("TODO 4: ollama_local.gerar")
