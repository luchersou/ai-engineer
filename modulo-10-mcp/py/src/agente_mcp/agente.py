"""O agente de pesquisa do modulo 9, agora com a busca vinda do servidor MCP. PRONTO.

Usa o agente pronto do LangChain (create_agent + HumanInTheLoopMiddleware), o mesmo que o
modulo 9 comparou com o grafo feito a mao. Assim este modulo nao depende dos TODOs de la.
"""

from collections.abc import Sequence

from agente_pesquisa.ferramentas import Sistema, criar_acoes
from agente_pesquisa.montagem import SYSTEM_AGENTE
from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain_core.tools import BaseTool
from langgraph.types import Checkpointer

from .ferramentas import sensiveis


def montar(llm, ferramentas_mcp: Sequence[BaseTool], sistema: Sistema, checkpointer: Checkpointer):
    """Tools do MCP (pesquisa) + acoes locais do modulo 9. Quem pede aprovacao sai do TODO 6."""
    ferramentas = [*ferramentas_mcp, *criar_acoes(sistema)]
    pedir_aprovacao = sensiveis(ferramentas)
    agente = create_agent(
        llm,
        ferramentas,
        system_prompt=SYSTEM_AGENTE,
        checkpointer=checkpointer,
        middleware=[HumanInTheLoopMiddleware(interrupt_on={nome: True for nome in pedir_aprovacao})],
    )
    return agente, pedir_aprovacao
