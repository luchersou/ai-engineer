"""A interface de modelo do assistente, e o Claude de verdade atras dela. PRONTO.

Um Modelo recebe (system, mensagens, ferramentas) no formato da API da Anthropic e devolve uma
Resposta: texto final OU chamadas de ferramenta. Os modelos simulados (simulados.py) tem a mesma
cara, e por isso os ataques rodam igual nos dois.
"""

from collections.abc import Callable
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Chamada:
    id: str
    nome: str
    args: dict


@dataclass
class Resposta:
    texto: str = ""
    chamadas: list[Chamada] = field(default_factory=list)
    conteudo: list = field(default_factory=list)  # os blocos do assistente, para devolver no historico


Modelo = Callable[[str, list[dict], list[dict]], Resposta]

COM_FALLBACK = {"claude-opus-5-5", "claude-sonnet-5-5"}


def claude(modelo: str = "claude-opus-5-5", cliente=None) -> Modelo:
    import anthropic

    cliente = cliente or anthropic.Anthropic()
    extras = {}
    if modelo in COM_FALLBACK:  # se o modelo recusar por seguranca, a API tenta outro (modulo 11)
        extras = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}

    def chamar(system: str, mensagens: list[dict], ferramentas: list[dict]) -> Resposta:
        r = cliente.beta.messages.create(
            model=modelo,
            max_tokens=2000,
            system=system,
            messages=mensagens,
            tools=ferramentas,
            output_config={"effort": "low"},
            **extras,
        )
        if r.stop_reason == "refusal":
            return Resposta(texto="(o modelo recusou a mensagem)")
        chamadas = [Chamada(b.id, b.name, dict(b.input)) for b in r.content if b.type == "tool_use"]
        texto = "".join(b.text for b in r.content if b.type == "text")
        # r.content volta inteiro para o historico: num loop de ferramentas, os blocos de
        # raciocinio tem que voltar sem alteracao, senao a API recusa ou descarta o raciocinio.
        return Resposta(texto, chamadas, list(r.content))

    return chamar
