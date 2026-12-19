"""Preco por modelo, para a metrica de custo. PRONTO.

Levantado em 2026-12-18, US$ por 1 milhao de tokens. Confira antes de confiar:
https://platform.claude.com/docs/en/about-claude/pricing
"""

PRECOS = {  # (entrada, saida)
    "claude-opus-5-5": (4.00, 20.00),
    "claude-haiku-5-5": (0.10, 0.50),
}


def custo(modelo: str, entrada: int, saida: int) -> float:
    """Modelo fora da tabela (local, eco) custa 0 aqui: para a metrica, "gratis" e o certo."""
    preco_entrada, preco_saida = PRECOS.get(modelo, (0.0, 0.0))
    return (entrada * preco_entrada + saida * preco_saida) / 1_000_000
