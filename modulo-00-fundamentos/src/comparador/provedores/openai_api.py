"""OpenAI (Responses API)."""

from openai import OpenAI

from ..tipos import MAX_TOKENS, AoReceberTexto, Cronometro, Resposta


def criar_cliente() -> OpenAI:
    return OpenAI()


def gerar(cliente, pergunta: str, modelo: str, ao_texto: AoReceberTexto) -> Resposta:
    """Aqui o SDK entrega eventos crus, e nao so texto: cada `evento.type` pede uma acao."""
    crono = Cronometro()
    pedacos: list[str] = []
    final = None
    stream = cliente.responses.create(
        model=modelo, input=pergunta, max_output_tokens=MAX_TOKENS, stream=True
    )
    for evento in stream:
        if evento.type == "response.output_text.delta":
            crono.marcar_texto()
            pedacos.append(evento.delta)
            ao_texto(evento.delta)
        elif evento.type in ("response.completed", "response.incomplete"):
            # incomplete = cortada (ex.: bateu no teto). Os tokens foram gastos do mesmo jeito.
            final = evento.response
        elif evento.type in ("response.failed", "error"):
            raise RuntimeError(f"a OpenAI devolveu {evento.type}: {evento}")
    if final is None:
        # A conexao caiu: meia resposta nao pode passar por inteira.
        raise RuntimeError("o stream acabou sem o evento final")

    return Resposta(
        provedor="openai",
        modelo=modelo,
        texto="".join(pedacos),
        tokens_entrada=final.usage.input_tokens,
        tokens_saida=final.usage.output_tokens,  # ja inclui o raciocinio
        ttft_s=crono.ttft_s,
        total_s=crono.total_s(),
        motivo_parada=final.status,
    )
