"""Uma chamada ao modelo, com as verificacoes que toda chamada precisa."""

import os
from dataclasses import dataclass
from typing import Any

MODELO = os.getenv("EXTRATOR_MODELO", "claude-opus-5-5")
MAX_TOKENS = 8000


class RespostaInutilizavel(RuntimeError):
    """O modelo recusou ou foi cortado. Nao ha JSON completo para validar."""


@dataclass
class Geracao:
    texto: str
    conteudo: Any  # blocos originais; devolva-os intactos se for continuar a conversa
    tokens_entrada: int
    tokens_saida: int


def chamar(cliente, *, system: str, mensagens: list[dict], formato: dict | None = None) -> Geracao:
    """`formato` e o valor de output_config.format (veja estruturado.py)."""
    # Extracao e tarefa simples: effort baixo gasta menos raciocinio, logo menos tokens.
    output_config: dict[str, Any] = {"effort": "low"}
    if formato is not None:
        output_config["format"] = formato

    r = cliente.messages.create(
        model=MODELO,
        max_tokens=MAX_TOKENS,
        system=system,
        messages=mensagens,
        output_config=output_config,
    )
    # Nestes dois casos nem o structured output garante JSON valido. Cheque ANTES do parse.
    if r.stop_reason in ("refusal", "max_tokens"):
        raise RespostaInutilizavel(f"stop_reason={r.stop_reason}")

    return Geracao(
        texto="".join(b.text for b in r.content if b.type == "text"),
        conteudo=r.content,
        tokens_entrada=r.usage.input_tokens,
        tokens_saida=r.usage.output_tokens,
    )
