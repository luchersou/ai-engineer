"""Chamada ao modelo, com as verificacoes de sempre. PRONTO."""

import os

MODELO = os.getenv("RAG_MODELO", "claude-opus-5-5")
MAX_TOKENS = 8000


class SemResposta(RuntimeError):
    """O modelo recusou ou foi cortado."""


def chamar(cliente, *, system: str, mensagens: list[dict], schema: dict | None = None, **extras):
    output_config: dict = {"effort": "low"}
    if schema is not None:
        output_config["format"] = {"type": "json_schema", "schema": schema}
    r = cliente.messages.create(
        model=MODELO,
        max_tokens=MAX_TOKENS,
        system=system,
        messages=mensagens,
        output_config=output_config,
        **extras,
    )
    if r.stop_reason in ("refusal", "max_tokens"):
        raise SemResposta(f"stop_reason={r.stop_reason}")
    return r


def texto_de(resposta) -> str:
    return "".join(b.text for b in resposta.content if b.type == "text")
