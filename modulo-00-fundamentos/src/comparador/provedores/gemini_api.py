"""Google Gemini (Interactions API)."""

from google import genai

from ..tipos import MAX_TOKENS, AoReceberTexto, Cronometro, Resposta  # noqa: F401


def criar_cliente() -> genai.Client:
    return genai.Client()


def gerar(cliente, pergunta: str, modelo: str, ao_texto: AoReceberTexto) -> Resposta:
    """TODO 3: implemente.

    Chamada:
        stream = cliente.interactions.create(
            model=..., input=pergunta,
            generation_config={"max_output_tokens": MAX_TOKENS}, stream=True
        )

    O campo aqui e `evento.event_type` (na OpenAI e `type`):
      - "step.delta": se `evento.delta.type == "text"`, o pedaco esta em `evento.delta.text`.
                      Outros tipos de delta (ex.: raciocinio) devem ser ignorados.
      - "interaction.completed": `evento.interaction` traz .status e .usage

    Armadilha: em `usage`, o raciocinio vem SEPARADO da resposta.
      entrada = total_input_tokens
      saida   = total_output_tokens + total_thought_tokens
    Esses campos podem ser None; trate como 0. Se voce esquecer o raciocinio,
    o Gemini vai parecer mais barato do que e.

    Como no TODO 2, levante RuntimeError se o stream acabar sem o evento final.
    """
    raise NotImplementedError("TODO 3: gemini_api.gerar")
