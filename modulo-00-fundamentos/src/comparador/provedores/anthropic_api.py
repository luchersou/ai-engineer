"""Anthropic (Messages API). O SDK ja junta os eventos; compare com openai_api.py, que faz isso a mao."""

import anthropic

from ..tipos import MAX_TOKENS, AoReceberTexto, Cronometro, Resposta


def criar_cliente() -> anthropic.Anthropic:
    # Acha sozinho a ANTHROPIC_API_KEY ou o login feito com `ant auth login`.
    return anthropic.Anthropic()


def gerar(cliente, pergunta: str, modelo: str, ao_texto: AoReceberTexto) -> Resposta:
    crono = Cronometro()
    with cliente.messages.stream(
        model=modelo,
        max_tokens=MAX_TOKENS,
        messages=[{"role": "user", "content": pergunta}],
    ) as stream:
        for pedaco in stream.text_stream:
            crono.marcar_texto()
            ao_texto(pedaco)
        # O SDK junta os eventos e devolve a mensagem inteira, com a contagem de tokens.
        final = stream.get_final_message()

    return Resposta(
        provedor="anthropic",
        modelo=modelo,
        # `content` e uma lista de blocos: texto, raciocinio, chamada de tool...
        texto="".join(b.text for b in final.content if b.type == "text"),
        tokens_entrada=final.usage.input_tokens,
        tokens_saida=final.usage.output_tokens,  # ja inclui o raciocinio
        ttft_s=crono.ttft_s,
        total_s=crono.total_s(),
        motivo_parada=final.stop_reason or "desconhecido",
    )
