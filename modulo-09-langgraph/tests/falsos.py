"""Modelo falso para LangGraph: segue um roteiro e guarda o que recebeu."""

from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import RunnableLambda
from langchain_core.tools import tool
from pydantic import Field


class ModeloFalso(BaseChatModel):
    """Cada item do roteiro e uma AIMessage (para o agente) ou um objeto (saida estruturada)."""

    roteiro: list = Field(default_factory=list)
    recebidos: list = Field(default_factory=list)
    tools: list = Field(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "falso"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs: Any) -> ChatResult:
        self.recebidos.append(messages)
        return ChatResult(generations=[ChatGeneration(message=self.roteiro.pop(0))])

    def bind_tools(self, tools, **kwargs):
        self.tools = [t.name for t in tools]
        return self

    def with_structured_output(self, schema, **kwargs):
        def responder(entrada):
            self.recebidos.append(entrada)
            return self.roteiro.pop(0)

        return RunnableLambda(responder)


def pede(*pedidos: tuple[str, dict], texto: str = "") -> AIMessage:
    """pede(("buscar_documentos", {"consulta": "x"})) -> AIMessage com tool_calls."""
    return AIMessage(texto, tool_calls=[{"name": n, "args": a, "id": f"c{i}-{n}"} for i, (n, a) in enumerate(pedidos)])


def ferramentas_falsas():
    """Uma de pesquisa e uma de acao, que registram as chamadas."""
    chamadas: list = []

    @tool
    def buscar_documentos(consulta: str) -> str:
        """Busca."""
        chamadas.append(("buscar_documentos", consulta))
        return f"achei sobre {consulta}"

    @tool
    def abrir_chamado(equipe: str, titulo: str) -> str:
        """Abre chamado."""
        chamadas.append(("abrir_chamado", equipe, titulo))
        return f"CH-0001 para {equipe}"

    return [buscar_documentos, abrir_chamado], chamadas


SENSIVEIS = frozenset({"abrir_chamado"})
