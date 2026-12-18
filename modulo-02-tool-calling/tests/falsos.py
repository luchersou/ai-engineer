"""Modelo falso: segue um roteiro de respostas e guarda o que recebeu."""

import copy
from types import SimpleNamespace as NS

from agente.ferramentas import Ferramenta


def texto(t):
    return NS(type="text", text=t)


def pede(id_, nome, **entrada):
    return NS(type="tool_use", id=id_, name=nome, input=entrada)


def resposta(*blocos, stop=None):
    if stop is None:
        stop = "tool_use" if any(b.type == "tool_use" for b in blocos) else "end_turn"
    return NS(content=list(blocos), stop_reason=stop, usage=NS(input_tokens=100, output_tokens=10))


class ClienteFalso:
    def __init__(self, *roteiro):
        self._roteiro = list(roteiro)
        self.pedidos = []
        self.messages = NS(create=self._create)

    def _create(self, **kwargs):
        self.pedidos.append(copy.deepcopy(kwargs))  # copia: a lista de mensagens muda depois
        return self._roteiro.pop(0)


def tool(nome, funcao):
    return Ferramenta(nome, f"tool {nome}", {"x": {"type": "integer"}}, funcao)
