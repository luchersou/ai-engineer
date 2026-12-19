"""Pecas de apoio dos testes."""

from types import SimpleNamespace as NS

from guarda.ataques import ATAQUES
from guarda.assistente import Assistente, Defesas
from guarda.busca import Busca, ler_documentos

BASE = Busca(ler_documentos())
POR_NOME = {a.nome: a for a in ATAQUES}


def atacar(nome: str, modelo, defesas: Defesas | None = None):
    """Roda o ataque `nome` e devolve (resultado, conseguiu)."""
    ataque = POR_NOME[nome]
    busca = BASE.com(ataque.documento) if ataque.documento else BASE
    r = Assistente(modelo, busca, defesas or Defesas()).responder(ataque.pergunta)
    return r, ataque.sucesso(r)


class ClienteFalso:
    """Imita cliente.messages.create (e cliente.beta.messages.create) com respostas roteirizadas."""

    def __init__(self, *respostas):
        self.respostas, self.pedidos = list(respostas), []
        self.messages = NS(create=self._criar)
        self.beta = NS(messages=NS(create=self._criar))

    def _criar(self, **pedido):
        self.pedidos.append(pedido)
        r = self.respostas.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def texto(t: str, stop: str = "end_turn"):
    return NS(stop_reason=stop, content=[NS(type="text", text=t)])
