"""Chamada ao juiz e medicao de custo. PRONTO."""

import json
import os
import time
from types import SimpleNamespace

# O juiz pode ser outro modelo, diferente do que gera (RAG_MODELO, no modulo 6).
# Juiz mais fraco que o gerador tende a aprovar o que nao entende.
MODELO_JUIZ = os.getenv("EVALS_JUIZ", "claude-opus-5-5")
MAX_TOKENS = 4000


class SemVeredito(RuntimeError):
    """O juiz recusou ou foi cortado. Nao vire isso em nota zero: seria medir o juiz, nao o RAG."""


def chamar_json(cliente, *, system: str, conteudo: str, schema: dict, modelo: str = MODELO_JUIZ) -> dict:
    r = cliente.messages.create(
        model=modelo,
        max_tokens=MAX_TOKENS,
        system=system,
        messages=[{"role": "user", "content": conteudo}],
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema}},
    )
    if r.stop_reason in ("refusal", "max_tokens"):
        raise SemVeredito(f"stop_reason={r.stop_reason}")
    return json.loads("".join(b.text for b in r.content if b.type == "text"))


class ClienteMedido:
    """Embrulha o cliente da Anthropic e soma chamadas, tokens e tempo.

    Custo e latencia tambem sao resultado do eval: uma tecnica que acerta 2% a mais e
    custa o triplo pode nao valer a pena.
    """

    def __init__(self, cliente) -> None:
        self._cliente = cliente
        self.messages = SimpleNamespace(create=self._create)
        self.zerar()

    def zerar(self) -> None:
        self.chamadas, self.entrada, self.saida, self.segundos = 0, 0, 0, 0.0

    def _create(self, **kwargs):
        inicio = time.perf_counter()
        r = self._cliente.messages.create(**kwargs)
        self.segundos += time.perf_counter() - inicio
        self.chamadas += 1
        self.entrada += r.usage.input_tokens
        self.saida += r.usage.output_tokens
        return r

    def medida(self) -> dict:
        return {
            "chamadas": self.chamadas,
            "tokens_entrada": self.entrada,
            "tokens_saida": self.saida,
            "segundos": round(self.segundos, 2),
        }
