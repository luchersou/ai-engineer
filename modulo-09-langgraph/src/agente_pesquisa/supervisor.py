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
from typing import Annotated, Literal, TypedDict

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AnyMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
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
    """PRONTO. Recebe a conversa e devolve a Decisao (saida estruturada, modulo 1)."""
    prompt = ChatPromptTemplate.from_messages(
        [("system", SYSTEM_SUPERVISOR), MessagesPlaceholder("messages"), ("human", "Qual o proximo passo?")]
    )
    cadeia = prompt | llm.with_structured_output(Decisao, method="json_schema")
    return lambda messages: cadeia.invoke({"messages": messages})


def supervisionar(
    estado: EstadoSupervisor, decidir: Callable[[list[AnyMessage]], Decisao], max_rodadas: int = MAX_RODADAS
) -> Command[Literal["pesquisador", "executor", "__end__"]]:
    """TODO 4: o no do supervisor. Decide e manda, num Command so.

      1. Se estado.get("rodadas", 0) >= max_rodadas: termine (goto=END) com uma AIMessage
         dizendo que parou pelo limite. Nao chame `decidir`.
      2. d = decidir(estado["messages"])
      3. d.proximo == "fim": goto=END, e a resposta final vira
         AIMessage(d.mensagem, name="supervisor").
      4. Senao: goto=d.proximo, e a tarefa vira HumanMessage(d.mensagem, name="supervisor"),
         para o especialista ler como um pedido. Some 1 em "rodadas".

    Por que Command e nao aresta condicional: aqui o no precisa decidir E escrever no estado
    ao mesmo tempo. Com aresta condicional, a decisao teria que ficar guardada no estado
    so para a aresta ler depois.
    """
    raise NotImplementedError("TODO 4: supervisionar")


def montar_supervisor(
    decidir: Callable[[list[AnyMessage]], Decisao], pesquisador, executor, checkpointer: Checkpointer = None
):
    """TODO 5: monte o grafo do desenho la em cima.

      g = StateGraph(EstadoSupervisor)
      - "supervisor": supervisionar com `decidir` (partial ou lambda),
        destinations=("pesquisador", "executor", END).
      - "pesquisador" e "executor": os subgrafos JA COMPILADOS, direto no add_node.
        Eles leem e escrevem "messages", que existe nos dois estados.
      - arestas: START -> "supervisor"; cada especialista -> "supervisor".
      - compile(checkpointer=checkpointer)

    O interrupt do executor sobe ate aqui: quem chamou o supervisor recebe a pergunta de
    aprovacao, e o Command(resume=...) desce de volta ate o no "aprovar" do subgrafo.
    """
    raise NotImplementedError("TODO 5: montar_supervisor")
