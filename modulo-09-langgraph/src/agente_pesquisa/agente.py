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
from typing import Annotated, Literal, TypedDict

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AnyMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool
from langgraph.graph import END
from langgraph.graph.message import add_messages
from langgraph.types import Checkpointer, Command, interrupt


class EstadoAgente(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]


def ultima_ia(messages: list[AnyMessage]) -> AIMessage | None:
    return next((m for m in reversed(messages) if isinstance(m, AIMessage)), None)


# --- Nos prontos -----------------------------------------------------------------------

def no_modelo(llm: BaseChatModel, ferramentas: Sequence[BaseTool], system: str):
    """PRONTO. O modelo ve o system e a conversa, e pode pedir tools."""
    com_tools = llm.bind_tools(ferramentas)

    def modelo(estado: EstadoAgente) -> dict:
        return {"messages": [com_tools.invoke([SystemMessage(system), *estado["messages"]])]}

    return modelo


def no_ferramentas(ferramentas: Sequence[BaseTool]):
    """PRONTO. Executa os pedidos da ultima mensagem do modelo que ainda nao tem resposta.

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


# --- TODOs -------------------------------------------------------------------------------

def rotear(estado: EstadoAgente, sensiveis: frozenset[str]) -> Literal["aprovar", "ferramentas", "__end__"]:
    """TODO 1: a aresta condicional que sai do no "modelo".

      - A ultima mensagem nao pede tool (sem tool_calls): END. O agente terminou.
      - Algum pedido e de uma tool em `sensiveis`: "aprovar".
      - Senao (so pesquisa): "ferramentas".

    A funcao so DECIDE o caminho; nao muda o estado. Em LangGraph, mudar e papel dos nos.
    """
    raise NotImplementedError("TODO 1: rotear")


def aprovar(estado: EstadoAgente, sensiveis: frozenset[str]) -> Command[Literal["ferramentas"]]:
    """TODO 2: pede a decisao humana para cada pedido sensivel da ultima mensagem.

    Para cada pedido cujo nome esta em `sensiveis` (os outros passam direto):

        decisao = interrupt({"tool": pedido["name"], "args": pedido["args"]})

    `interrupt` PARA o grafo e grava o estado no checkpointer. Quando alguem chama
    grafo.invoke(Command(resume=...), config), o no roda DE NOVO desde o comeco, e cada
    interrupt devolve o valor de resume, na ordem. A decisao e um dict:

      - {"decisao": "aprovar"}: nada a fazer, o pedido segue.
      - {"decisao": "editar", "args": {...}}: troque os args desse pedido.
      - {"decisao": "rejeitar", "motivo": "..."}: crie
        ToolMessage(f"Rejeitado pela pessoa: {motivo}", tool_call_id=pedido["id"], name=pedido["name"])
        O modelo precisa de uma resposta para cada pedido, ou a proxima chamada a API falha.

    No fim, devolva Command(goto="ferramentas", update={"messages": novas}), em que `novas`:
      - tem as ToolMessages das rejeicoes;
      - se houve edicao, comeca com uma COPIA da AIMessage com os args trocados e o MESMO id
        (ia.model_copy(update={"tool_calls": [...]})). Mesmo id = o add_messages substitui
        a mensagem antiga em vez de acrescentar outra.

    Cuidado: como o no roda de novo a cada resume, nada antes de um interrupt pode ter
    efeito colateral (gravar, enviar, cobrar). Aqui so lemos o estado, entao tudo bem.
    """
    raise NotImplementedError("TODO 2: aprovar")


def montar_agente(
    llm: BaseChatModel,
    ferramentas: Sequence[BaseTool],
    sensiveis: frozenset[str],
    system: str,
    checkpointer: Checkpointer = None,
    nome: str = "agente",
):
    """TODO 3: monte e compile o grafo do desenho la em cima.

      g = StateGraph(EstadoAgente)
      - nos: "modelo" (no_modelo), "ferramentas" (no_ferramentas) e "aprovar".
        rotear e aprovar recebem `sensiveis`: use functools.partial ou uma lambda.
      - arestas: START -> "modelo"; "ferramentas" -> "modelo".
      - aresta condicional: g.add_conditional_edges("modelo", <rotear com sensiveis>).
      - "aprovar" nao precisa de aresta: o Command(goto=...) que ele devolve ja diz para onde
        ir. Passe destinations=("ferramentas",) no add_node, para o desenho do grafo saber.
      - return g.compile(checkpointer=checkpointer, name=nome)

    Sem checkpointer, o interrupt nao tem onde guardar o estado e da erro. Dentro do
    supervisor (TODO 5), o subgrafo vem sem checkpointer e usa o do grafo pai.
    """
    raise NotImplementedError("TODO 3: montar_agente")
