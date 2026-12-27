"""O agente de pesquisa do modulo 9, agora com a busca vinda do servidor MCP.

Usa o agente pronto do LangChain (create_agent + HumanInTheLoopMiddleware), o mesmo que o
modulo 9 comparou com o grafo feito a mao. As duas versoes se comportam igual; esta tem menos codigo.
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
    """Tools do MCP + acoes locais do modulo 9. Quem pede aprovacao sai de `sensiveis`.

    Se o servidor ja oferece uma acao com o mesmo nome (abrir_chamado, com MCP_ACOES=1), vale a
    dele: duas tools com o mesmo nome confundem o modelo, e a API recusa a requisicao.
    """
    do_servidor = {f.name for f in ferramentas_mcp}
    ferramentas = [*ferramentas_mcp, *(a for a in criar_acoes(sistema) if a.name not in do_servidor)]
    pedir_aprovacao = sensiveis(ferramentas)
    agente = create_agent(
        llm,
        ferramentas,
        system_prompt=SYSTEM_AGENTE,
        checkpointer=checkpointer,
        middleware=[HumanInTheLoopMiddleware(interrupt_on={nome: True for nome in pedir_aprovacao})],
    )
    return agente, pedir_aprovacao
