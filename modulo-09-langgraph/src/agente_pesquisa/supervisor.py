r"""Multi-agente: um supervisor que delega para dois agentes especialistas.

    START -> supervisor --> pesquisador (subgrafo: so buscar_documentos)  --+
                ^      \--> executor    (subgrafo: so acoes, com aprovacao) --+
                |       \--> END                                             |
                +------------------------------------------------------------+

Hierarquico: cada especialista e o grafo do agente.py, usado como um no. O supervisor nao
sabe como eles trabalham; so ve as mensagens que eles deixam.

Por que dividir: cada agente tem menos tools e um system mais focado, e o que so le nunca
consegue agir. O custo: mais chamadas ao modelo, e o supervisor pode errar o roteamento.
"""

from collections.abc import Callable
from functools import partial
from typing import Annotated, Literal, TypedDict

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.types import Checkpointer, Command
from pydantic import BaseModel, Field

MAX_RODADAS = 6  # sem limite, dois agentes podem se passar a bola para sempre


class EstadoSupervisor(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]  # a mesma chave dos subgrafos
    rodadas: int


class Decisao(BaseModel):
    proximo: Literal["pesquisador", "executor", "fim"]
    mensagem: str = Field(
        description="Para um especialista: a tarefa, completa e sem ambiguidade. "
        "Para 'fim': a resposta final para a pessoa, com as fontes."
    )


SYSTEM_SUPERVISOR = """Voce coordena dois especialistas para atender um funcionario da Rota Norte.
- pesquisador: busca nos documentos internos. Nao age.
- executor: abre chamados e envia mensagens. Toda acao passa por aprovacao humana.

Regras:
- Pesquise antes de agir: o executor so recebe tarefas com os dados ja confirmados (equipe, pessoa, codigo).
- Mande uma tarefa por vez, com tudo o que o especialista precisa saber.
- Escolha 'fim' quando a pessoa ja tiver a resposta, ou se uma acao foi rejeitada e nao houver alternativa.
- Na resposta final, cite as fontes que o pesquisador trouxe, entre colchetes."""


def criar_decisor(llm: BaseChatModel) -> Callable[[list[AnyMessage]], Decisao]:
    """Recebe a conversa e devolve a Decisao (saida estruturada, modulo 1)."""
    prompt = ChatPromptTemplate.from_messages(
        [("system", SYSTEM_SUPERVISOR), MessagesPlaceholder("messages"), ("human", "Qual o proximo passo?")]
    )
    cadeia = prompt | llm.with_structured_output(Decisao, method="json_schema")
    return lambda messages: cadeia.invoke({"messages": messages})


def supervisionar(
    estado: EstadoSupervisor, decidir: Callable[[list[AnyMessage]], Decisao], max_rodadas: int = MAX_RODADAS
) -> Command[Literal["pesquisador", "executor", "__end__"]]:
    """O no do supervisor: decide e manda, num Command so.

    Por que Command e nao aresta condicional: aqui o no precisa decidir E escrever no estado
    ao mesmo tempo. Com aresta condicional, a decisao teria que ficar guardada no estado
    so para a aresta ler depois.
    """
    rodadas = estado.get("rodadas", 0)
    if rodadas >= max_rodadas:  # antes de decidir: nao gasta mais uma chamada so para parar
        aviso = f"Parei no limite de {max_rodadas} rodadas sem concluir o pedido."
        return Command(goto=END, update={"messages": [AIMessage(aviso, name="supervisor")]})

    d = decidir(estado["messages"])
    if d.proximo == "fim":
        return Command(goto=END, update={"messages": [AIMessage(d.mensagem, name="supervisor")]})
    # HumanMessage: o especialista le a tarefa como um pedido, nao como algo que ele mesmo disse.
    tarefa = HumanMessage(d.mensagem, name="supervisor")
    return Command(goto=d.proximo, update={"messages": [tarefa], "rodadas": rodadas + 1})


def montar_supervisor(
    decidir: Callable[[list[AnyMessage]], Decisao], pesquisador, executor, checkpointer: Checkpointer = None
):
    """Monta o grafo do desenho la em cima. `pesquisador` e `executor` ja vem compilados.

    Os subgrafos entram direto como nos porque leem e escrevem "messages", que existe nos dois
    estados. O interrupt do executor sobe ate aqui: quem chamou o supervisor recebe a pergunta
    de aprovacao, e o Command(resume=...) desce de volta ate o no "aprovar" do subgrafo.
    """
    g = StateGraph(EstadoSupervisor)
    g.add_node(
        "supervisor", partial(supervisionar, decidir=decidir), destinations=("pesquisador", "executor", END)
    )
    g.add_node("pesquisador", pesquisador)
    g.add_node("executor", executor)
    g.add_edge(START, "supervisor")
    g.add_edge("pesquisador", "supervisor")
    g.add_edge("executor", "supervisor")
    return g.compile(checkpointer=checkpointer)
