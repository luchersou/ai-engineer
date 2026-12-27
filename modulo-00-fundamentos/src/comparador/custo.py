"""Preco por modelo e calculo de custo."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Preco:
    entrada: float  # US$ por 1 milhao de tokens
    saida: float


# Levantado em 2026-12-15. Precos mudam: confira antes de confiar.
#   https://platform.claude.com/docs/en/about-claude/pricing
#   https://developers.openai.com/api/docs/pricing
#   https://aistudio.google.com/docs/pricing
PRECOS: dict[str, Preco] = {
    "claude-opus-5-5": Preco(4.00, 20.00),
    "claude-haiku-5-5": Preco(0.10, 0.50),  # prompts ate 100 mil tokens
    "gpt-6.2-sol": Preco(2.00, 10.00),
    "gpt-6-luna": Preco(0.10, 0.50),
    "gemini-4-hydrogen": Preco(1.50, 7.50),
    "gemini-3.5-flash-lite": Preco(0.30, 2.50),
}


def calcular_custo(modelo: str, tokens_entrada: int, tokens_saida: int) -> float | None:
    """Custo em dolares, ou None se o modelo nao esta na tabela (ex.: local).

    None e nao 0: "nao sei o preco" e diferente de "e gratis".
    """
    preco = PRECOS.get(modelo)
    if preco is None:
        return None
    # O preco e por 1 milhao de tokens, e a saida custa mais que a entrada.
    return (tokens_entrada * preco.entrada + tokens_saida * preco.saida) / 1_000_000
