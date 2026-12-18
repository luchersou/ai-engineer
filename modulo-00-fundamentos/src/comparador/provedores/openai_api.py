"""OpenAI (Responses API)."""

from openai import OpenAI

from ..tipos import MAX_TOKENS, AoReceberTexto, Cronometro, Resposta  # noqa: F401


def criar_cliente() -> OpenAI:
    return OpenAI()


def gerar(cliente, pergunta: str, modelo: str, ao_texto: AoReceberTexto) -> Resposta:
    """TODO 2: implemente usando anthropic_api.py como modelo.

    Chamada:
        stream = cliente.responses.create(
            model=..., input=pergunta, max_output_tokens=MAX_TOKENS, stream=True
        )

    Aqui voce itera eventos crus, em vez de receber so texto. Olhe `evento.type`:
      - "response.output_text.delta": pedaco de texto em `evento.delta`
      - "response.completed":         fim normal
      - "response.incomplete":        cortado (ex.: bateu no max_output_tokens)
      - "response.failed" / "error":  deu errado; levante RuntimeError

    Nos eventos completed e incomplete, `evento.response` traz:
      .usage.input_tokens, .usage.output_tokens (ja inclui o raciocinio) e .status,
      que serve como motivo_parada.

    Se o stream terminar sem completed nem incomplete, levante RuntimeError:
    a conexao caiu, e meia resposta nao pode passar por inteira.
    """
    raise NotImplementedError("TODO 2: openai_api.gerar")
