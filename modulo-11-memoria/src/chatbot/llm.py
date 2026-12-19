"""Chamadas ao modelo. PRONTO.

Dois modelos, cada um no que faz melhor:
- MODELO conversa com a pessoa (Opus 5.5 por padrao).
- MODELO_BARATO faz o trabalho de bastidor: extrair memorias e resumir (Haiku 5.5, ~40x mais barato).
"""

import os

MODELO = os.getenv("CHAT_MODELO", "claude-opus-5-5")
MODELO_BARATO = os.getenv("CHAT_MODELO_BARATO", "claude-haiku-5-5")
MAX_TOKENS = 8000

# Modelos que aceitam o fallback do servidor: se o modelo recusar por politica, a API refaz a
# mesma requisicao em outro modelo, na mesma chamada. O Haiku 5.5 nao tem.
COM_FALLBACK = {"claude-opus-5-5", "claude-sonnet-5-5"}


class Recusa(RuntimeError):
    """O modelo (e o fallback, se houve) recusou responder."""


def chamar(cliente, modelo: str = MODELO, **requisicao):
    """`requisicao` traz system, messages e cache_control (de contexto.montar)."""
    extras = {}
    if modelo in COM_FALLBACK:
        extras = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
    resposta = cliente.beta.messages.create(
        model=modelo,
        max_tokens=MAX_TOKENS,
        output_config={"effort": "low"},  # conversa nao precisa de raciocinio longo
        **extras,
        **requisicao,
    )
    if resposta.stop_reason == "refusal":
        raise Recusa("O modelo nao quis responder a essa mensagem.")
    return resposta


def texto_de(resposta) -> str:
    return "".join(b.text for b in resposta.content if b.type == "text")
