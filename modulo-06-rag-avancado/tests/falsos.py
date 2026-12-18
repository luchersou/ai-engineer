"""Modelo falso: segue um roteiro de respostas e guarda o que recebeu."""

import copy
from types import SimpleNamespace as NS


def texto(t):
    return NS(type="text", text=t)


def pede(id_, nome, consulta):
    return NS(type="tool_use", id=id_, name=nome, input={"consulta": consulta})


class ClienteFalso:
    """Cada item do roteiro e um texto ou uma lista de blocos."""

    def __init__(self, *roteiro):
        self._roteiro = list(roteiro)
        self.pedidos = []
        self.messages = NS(create=self._create)

    def _create(self, **kwargs):
        self.pedidos.append(copy.deepcopy(kwargs))
        item = self._roteiro.pop(0)
        blocos = [texto(item)] if isinstance(item, str) else item
        parada = "tool_use" if any(b.type == "tool_use" for b in blocos) else "end_turn"
        return NS(content=blocos, stop_reason=parada, usage=NS(input_tokens=1, output_tokens=1))
