"""O loop do agente. Um agente e isto: um LLM, tools e um while."""

import logging
import os
from dataclasses import dataclass

from .execucao import responder_todas  # noqa: F401  (usado no TODO 3)
from .ferramentas import Ferramenta

log = logging.getLogger("agente")

MODELO = os.getenv("AGENTE_MODELO", "claude-opus-5-5")
MAX_TOKENS = 8000

SYSTEM = """Voce e um assistente interno de uma empresa. Responda em portugues, de forma curta.
Use as tools para obter fatos e fazer contas. Se uma tool falhar ou nao achar nada,
diga isso com clareza em vez de inventar a resposta."""


@dataclass
class RespostaAgente:
    texto: str
    passos: int  # quantas vezes o modelo foi chamado
    tokens_entrada: int  # soma de todos os passos
    tokens_saida: int
    mensagens: list[dict]


class AgenteParou(RuntimeError):
    """O modelo recusou ou foi cortado no meio."""


class LimiteDePassos(RuntimeError):
    """O agente nao terminou dentro de max_passos."""


def chamar_modelo(cliente, mensagens: list[dict], ferramentas: dict[str, Ferramenta]):
    """PRONTO: uma chamada a API, sem loop."""
    r = cliente.messages.create(
        model=MODELO,
        max_tokens=MAX_TOKENS,
        system=SYSTEM,
        tools=[f.definicao() for f in ferramentas.values()],
        messages=mensagens,
        output_config={"effort": "medium"},
    )
    for bloco in r.content:
        if bloco.type == "tool_use":
            log.info("  -> %s(%s)", bloco.name, bloco.input)
    return r


def texto_de(resposta) -> str:
    return "".join(b.text for b in resposta.content if b.type == "text")


def rodar_agente(
    cliente, pergunta: str, ferramentas: dict[str, Ferramenta], max_passos: int = 10
) -> RespostaAgente:
    """TODO 3: implemente o loop.

    Comece com mensagens = [{"role": "user", "content": pergunta}].
    Repita no maximo max_passos vezes:

      1. Chame chamar_modelo(cliente, mensagens, ferramentas) e some os tokens de `r.usage`.
      2. Acrescente {"role": "assistant", "content": r.content} as mensagens.
         O content INTEIRO, nao so o texto: ele leva os blocos tool_use, que os
         resultados vao referenciar, e os de raciocinio, que a API quer de volta intactos.
      3. Decida pelo r.stop_reason:
           "end_turn"  terminou: devolva RespostaAgente (texto_de(r) da o texto)
           "tool_use"  separe os blocos com type == "tool_use", chame responder_todas e
                       acrescente UMA mensagem {"role": "user", "content": <todos os resultados>}
           outro       levante AgenteParou citando o motivo. Nao execute nada: em "max_tokens"
                       a chamada pode ter vindo pela metade.

    Saiu do loop sem terminar: levante LimiteDePassos. Sem esse teto, um agente
    confuso gasta dinheiro para sempre.
    """
    raise NotImplementedError("TODO 3: rodar_agente")
