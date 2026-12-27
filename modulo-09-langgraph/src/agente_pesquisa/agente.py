r"""Agente ReAct com aprovacao humana, montado no grafo a mao.

E o loop do modulo 2 (chamar o modelo -> executar tools -> devolver), agora como grafo:

    START -> modelo --(sem tool)--------------------------> END
               ^   \--(so pesquisa)--> ferramentas --+
               |    \--(alguma acao)--> aprovar ------+ (aprova, edita ou rejeita)
               +-------------------------------------+

Cada no recebe o estado e devolve SO o que mudou. Quem junta e o reducer: em `messages`,
o add_messages acrescenta mensagens novas e SUBSTITUI as que tem o mesmo id.
"""

from collections.abc import Sequence
from functools import partial
from typing import Annotated, Literal, TypedDict

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AnyMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.types import Checkpointer, Command, interrupt


class EstadoAgente(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]


def ultima_ia(messages: list[AnyMessage]) -> AIMessage | None:
    return next((m for m in reversed(messages) if isinstance(m, AIMessage)), None)


# --- Nos ---------------------------------------------------------------------------------

def no_modelo(llm: BaseChatModel, ferramentas: Sequence[BaseTool], system: str):
    """O modelo ve o system e a conversa, e pode pedir tools."""
    com_tools = llm.bind_tools(ferramentas)

    def modelo(estado: EstadoAgente) -> dict:
        return {"messages": [com_tools.invoke([SystemMessage(system), *estado["messages"]])]}

    return modelo


def no_ferramentas(ferramentas: Sequence[BaseTool]):
    """Executa os pedidos da ultima mensagem do modelo que ainda nao tem resposta.

    Por que nao o ToolNode pronto: ele executa TODOS os pedidos da mensagem. Se a pessoa
    rejeitou um, o no de aprovacao ja escreveu a resposta dele ("rejeitado"), e este no
    precisa pular esse pedido.
    """
    por_nome = {f.name: f for f in ferramentas}

    def ferramentas_(estado: EstadoAgente) -> dict:
        msgs = estado["messages"]
        ia = ultima_ia(msgs)
        respondidos = {m.tool_call_id for m in msgs[msgs.index(ia):] if isinstance(m, ToolMessage)}
        saida = []
        for pedido in ia.tool_calls:
            if pedido["id"] in respondidos:
                continue
            try:
                resultado, status = por_nome[pedido["name"]].invoke(pedido["args"]), "success"
            except Exception as erro:  # o erro volta para o modelo, como no modulo 2
                resultado, status = f"Erro: {erro}", "error"
            saida.append(ToolMessage(str(resultado), tool_call_id=pedido["id"], name=pedido["name"], status=status))
        return {"messages": saida}

    return ferramentas_


# --- Caminhos, aprovacao e montagem ------------------------------------------------------

def rotear(estado: EstadoAgente, sensiveis: frozenset[str]) -> Literal["aprovar", "ferramentas", "__end__"]:
    """A aresta condicional que sai do no "modelo".

    So DECIDE o caminho; nao muda o estado. Em LangGraph, mudar e papel dos nos.
    """
    pedidos = getattr(estado["messages"][-1], "tool_calls", None)
    if not pedidos:
        return END
    # Basta UM pedido sensivel para a mensagem inteira passar pela aprovacao.
    if any(p["name"] in sensiveis for p in pedidos):
        return "aprovar"
    return "ferramentas"


def aprovar(estado: EstadoAgente, sensiveis: frozenset[str]) -> Command[Literal["ferramentas"]]:
    """Pede a decisao humana para cada pedido sensivel da ultima mensagem.

    A decisao e um dict:
      {"decisao": "aprovar"} | {"decisao": "editar", "args": {...}} | {"decisao": "rejeitar", "motivo": "..."}

    `interrupt` PARA o grafo e grava o estado no checkpointer. No resume, este no roda DE NOVO
    desde o comeco, e cada interrupt ja respondido devolve a sua resposta, na ordem. Por isso
    nada antes de um interrupt pode ter efeito colateral (gravar, enviar, cobrar): repetiria.
    """
    ia = ultima_ia(estado["messages"])
    pedidos, rejeicoes, editou = [], [], False
    for pedido in ia.tool_calls:
        if pedido["name"] in sensiveis:
            decisao = interrupt({"tool": pedido["name"], "args": pedido["args"]})
            match decisao["decisao"]:
                case "aprovar":
                    pass
                case "editar":
                    pedido, editou = {**pedido, "args": decisao["args"]}, True
                case "rejeitar":
                    # Todo pedido precisa de uma resposta, ou a proxima chamada a API falha.
                    rejeicoes.append(ToolMessage(
                        f"Rejeitado pela pessoa: {decisao['motivo']}", tool_call_id=pedido["id"], name=pedido["name"]
                    ))
                case outra:
                    # Falhar fechado: decisao desconhecida nunca vira aprovacao.
                    raise ValueError(f"Decisao desconhecida: {outra!r}")
        pedidos.append(pedido)
    # Mesmo id: o add_messages SUBSTITUI a mensagem original em vez de acrescentar outra.
    corrigida = [ia.model_copy(update={"tool_calls": pedidos})] if editou else []
    return Command(goto="ferramentas", update={"messages": [*corrigida, *rejeicoes]})


def montar_agente(
    llm: BaseChatModel,
    ferramentas: Sequence[BaseTool],
    sensiveis: frozenset[str],
    system: str,
    checkpointer: Checkpointer = None,
    nome: str = "agente",
):
    """Monta e compila o grafo do desenho la em cima.

    Sem checkpointer, o interrupt nao tem onde guardar o estado e da erro. Dentro do
    supervisor, o subgrafo vem sem checkpointer e usa o do grafo pai.
    """
    g = StateGraph(EstadoAgente)
    g.add_node("modelo", no_modelo(llm, ferramentas, system))
    g.add_node("ferramentas", no_ferramentas(ferramentas))
    # Sem aresta saindo de "aprovar": o Command(goto=...) dele ja diz para onde ir.
    # `destinations` so informa o desenho do grafo (get_graph).
    g.add_node("aprovar", partial(aprovar, sensiveis=sensiveis), destinations=("ferramentas",))

    g.add_edge(START, "modelo")
    g.add_conditional_edges("modelo", partial(rotear, sensiveis=sensiveis), ["aprovar", "ferramentas", END])
    g.add_edge("ferramentas", "modelo")
    return g.compile(checkpointer=checkpointer, name=nome)
