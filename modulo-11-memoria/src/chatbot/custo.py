"""Quanto custou cada resposta, separando o que veio do cache. PRONTO.

Precos levantados em 2026-12-18, por 1 milhao de tokens. Confira antes de confiar:
https://platform.claude.com/docs/en/about-claude/pricing

Escrever no cache (TTL de 5 min) custa 1,25x a entrada; ler custa bem menos que a entrada
(0,05x no Opus 5.5; ~0,1x no Haiku 5.5). Por isso o cache so compensa a partir da 2a leitura.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Preco:
    entrada: float
    saida: float
    leitura_cache: float
    escrita_cache: float  # TTL de 5 minutos


PRECOS = {
    "claude-opus-5-5": Preco(entrada=4.00, saida=20.00, leitura_cache=0.20, escrita_cache=5.00),
    "claude-haiku-5-5": Preco(entrada=0.10, saida=0.50, leitura_cache=0.01, escrita_cache=0.125),
}


def custo(modelo: str, usage) -> float | None:
    """Dolares de uma resposta. `usage` e o response.usage do SDK (ou algo com os mesmos campos)."""
    preco = PRECOS.get(modelo)
    if preco is None:
        return None
    return (
        usage.input_tokens * preco.entrada
        + (usage.cache_read_input_tokens or 0) * preco.leitura_cache
        + (usage.cache_creation_input_tokens or 0) * preco.escrita_cache
        + usage.output_tokens * preco.saida
    ) / 1_000_000
