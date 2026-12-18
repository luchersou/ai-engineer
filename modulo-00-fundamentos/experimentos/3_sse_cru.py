"""O que passa no fio durante um streaming: Server-Sent Events, sem o SDK interpretar.

SSE e uma resposta HTTP que fica aberta e manda linhas de texto:
    event: content_block_delta
    data: {"type": "content_block_delta", ...}
    (linha em branco = fim do evento)

Uso: uv run python experimentos/3_sse_cru.py   (precisa de credencial da Anthropic)
"""

import anthropic

cliente = anthropic.Anthropic()
with cliente.messages.with_streaming_response.create(
    model="claude-opus-5-5",
    max_tokens=2000,
    messages=[{"role": "user", "content": "Conte de 1 a 5."}],
    stream=True,
) as resposta:
    print("content-type:", resposta.headers.get("content-type"), "\n")
    for linha in resposta.iter_lines():
        print(linha)
