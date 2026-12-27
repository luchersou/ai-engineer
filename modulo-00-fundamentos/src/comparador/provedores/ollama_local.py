"""Ollama: modelo rodando na sua maquina."""

import ollama

from ..tipos import MAX_TOKENS, AoReceberTexto, Cronometro, Resposta


def criar_cliente() -> ollama.Client:
    return ollama.Client()  # http://localhost:11434


def gerar(cliente, pergunta: str, modelo: str, ao_texto: AoReceberTexto) -> Resposta:
    """Sem eventos com nome: cada parte traz um pedaco de texto, e a ultima traz as contagens."""
    crono = Cronometro()
    pedacos: list[str] = []
    final = None
    stream = cliente.chat(
        model=modelo,
        messages=[{"role": "user", "content": pergunta}],
        options={"num_predict": MAX_TOKENS},
        stream=True,
    )
    for parte in stream:
        texto = parte.message.content
        if texto:  # vazio ou None nao e o primeiro token: contar falsearia o TTFT
            crono.marcar_texto()
            pedacos.append(texto)
            ao_texto(texto)
        if parte.done:
            final = parte
    if final is None:
        raise RuntimeError("o stream acabou sem a parte final")

    return Resposta(
        provedor="ollama",
        modelo=modelo,
        texto="".join(pedacos),
        # O Ollama omite a contagem de entrada quando o prompt ja estava no cache dele.
        tokens_entrada=final.prompt_eval_count or 0,
        tokens_saida=final.eval_count or 0,
        ttft_s=crono.ttft_s,
        total_s=crono.total_s(),
        motivo_parada=final.done_reason or "desconhecido",
    )
