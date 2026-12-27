"""Google Gemini (Interactions API)."""

from google import genai

from ..tipos import MAX_TOKENS, AoReceberTexto, Cronometro, Resposta


def criar_cliente() -> genai.Client:
    return genai.Client()


def gerar(cliente, pergunta: str, modelo: str, ao_texto: AoReceberTexto) -> Resposta:
    """Mesma ideia da OpenAI, com outros nomes: o campo aqui e `event_type`, nao `type`."""
    crono = Cronometro()
    pedacos: list[str] = []
    final = None
    stream = cliente.interactions.create(
        model=modelo,
        input=pergunta,
        generation_config={"max_output_tokens": MAX_TOKENS},
        stream=True,
    )
    for evento in stream:
        # Ha deltas de outros tipos (ex.: raciocinio), que nao sao a resposta.
        if evento.event_type == "step.delta" and evento.delta.type == "text":
            crono.marcar_texto()
            pedacos.append(evento.delta.text)
            ao_texto(evento.delta.text)
        elif evento.event_type == "interaction.completed":
            final = evento.interaction
    if final is None:
        raise RuntimeError("o stream acabou sem o evento final")

    uso = final.usage
    return Resposta(
        provedor="gemini",
        modelo=modelo,
        texto="".join(pedacos),
        tokens_entrada=uso.total_input_tokens or 0,
        # Aqui o raciocinio vem SEPARADO. Sem soma-lo, o Gemini pareceria mais barato do que e.
        tokens_saida=(uso.total_output_tokens or 0) + (uso.total_thought_tokens or 0),
        ttft_s=crono.ttft_s,
        total_s=crono.total_s(),
        motivo_parada=final.status,
    )
