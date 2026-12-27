"""O loop do agente. Um agente e isto: um LLM, tools e um while."""

import logging
import os
from dataclasses import dataclass

from .execucao import responder_todas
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
    """Uma chamada a API, sem loop."""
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
    """Chama o modelo, executa o que ele pediu, devolve o resultado e repete ate ele terminar."""
    mensagens: list[dict] = [{"role": "user", "content": pergunta}]
    entrada = saida = 0
    for passo in range(1, max_passos + 1):
        r = chamar_modelo(cliente, mensagens, ferramentas)
        entrada += r.usage.input_tokens
        saida += r.usage.output_tokens
        # O content INTEIRO, nao so o texto: leva os blocos tool_use, que os resultados
        # referenciam, e os de raciocinio, que a API quer de volta intactos.
        mensagens.append({"role": "assistant", "content": r.content})

        if r.stop_reason == "end_turn":
            return RespostaAgente(texto_de(r), passo, entrada, saida, mensagens)
        if r.stop_reason != "tool_use":
            # Em "max_tokens" a chamada pode ter vindo pela metade: nao execute nada.
            raise AgenteParou(f"stop_reason={r.stop_reason}")

        chamadas = [b for b in r.content if b.type == "tool_use"]
        # UMA mensagem com todos os resultados, mesmo que sejam varios.
        mensagens.append({"role": "user", "content": responder_todas(ferramentas, chamadas)})

    # Sem este teto, um agente confuso gasta dinheiro para sempre.
    raise LimiteDePassos(f"nao terminou em {max_passos} passos")
