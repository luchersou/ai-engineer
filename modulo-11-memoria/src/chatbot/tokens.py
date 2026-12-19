"""Contar tokens sem chamar a API. PRONTO.

A conta exata e do tokenizer do modelo (client.messages.count_tokens). Para decidir "a conversa
ficou grande demais?" a cada turno, uma estimativa basta e e gratis: em portugues, ~3,5
caracteres por token. experimentos/cache.py compara a estimativa com a conta exata.
"""


def estimar(texto: str) -> int:
    return max(1, round(len(texto) / 3.5))


def tokens_mensagem(mensagem: dict) -> int:
    conteudo = mensagem["content"]
    if isinstance(conteudo, str):
        return estimar(conteudo)
    return sum(estimar(bloco.get("text", "")) for bloco in conteudo)
