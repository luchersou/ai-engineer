"""O no de aprovacao, sozinho, num grafo minimo: START -> aprovar -> ferramentas(falso) -> END."""

from functools import partial

from falsos import SENSIVEIS, pede
from langchain_core.messages import HumanMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

from agente_pesquisa.agente import EstadoAgente, aprovar

BUSCA = ("buscar_documentos", {"consulta": "x"})
CHAMADO = ("abrir_chamado", {"equipe": "Prisma", "titulo": "t"})
MENSAGEM = ("abrir_chamado", {"equipe": "Atlas", "titulo": "outro"})


def grafo_minimo():
    g = StateGraph(EstadoAgente)
    g.add_node("aprovar", partial(aprovar, sensiveis=SENSIVEIS), destinations=("ferramentas",))
    g.add_node("ferramentas", lambda e: {})
    g.add_edge(START, "aprovar")
    g.add_edge("ferramentas", END)
    return g.compile(checkpointer=InMemorySaver())


def comecar(*pedidos):
    grafo, config = grafo_minimo(), {"configurable": {"thread_id": "t"}}
    ia = pede(*pedidos)
    ia.id = "ia-1"
    saida = grafo.invoke({"messages": [HumanMessage("?"), ia]}, config)
    return grafo, config, saida


def test_para_e_mostra_o_pedido():
    _, _, saida = comecar(BUSCA, CHAMADO)
    (pendente,) = saida["__interrupt__"]
    assert pendente.value == {"tool": "abrir_chamado", "args": {"equipe": "Prisma", "titulo": "t"}}


def test_aprovar_nao_muda_nada():
    grafo, config, _ = comecar(CHAMADO)
    msgs = grafo.invoke(Command(resume={"decisao": "aprovar"}), config)["messages"]
    assert len(msgs) == 2 and msgs[-1].tool_calls[0]["args"]["equipe"] == "Prisma"


def test_editar_substitui_a_mensagem_pelo_id():
    grafo, config, _ = comecar(BUSCA, CHAMADO)
    novo = {"equipe": "Atlas", "titulo": "t2"}
    msgs = grafo.invoke(Command(resume={"decisao": "editar", "args": novo}), config)["messages"]
    assert len(msgs) == 2  # substituiu, nao acrescentou
    assert msgs[-1].id == "ia-1"
    assert [p["args"] for p in msgs[-1].tool_calls] == [{"consulta": "x"}, novo]


def test_rejeitar_responde_o_pedido():
    grafo, config, _ = comecar(CHAMADO)
    msgs = grafo.invoke(Command(resume={"decisao": "rejeitar", "motivo": "equipe errada"}), config)["messages"]
    resposta = msgs[-1]
    assert isinstance(resposta, ToolMessage)
    assert resposta.tool_call_id == "c0-abrir_chamado" and "equipe errada" in resposta.content


def test_uma_pergunta_por_acao():
    grafo, config, _ = comecar(CHAMADO, MENSAGEM)
    segunda = grafo.invoke(Command(resume={"decisao": "aprovar"}), config)["__interrupt__"]
    assert segunda[0].value["args"]["equipe"] == "Atlas"
    msgs = grafo.invoke(Command(resume={"decisao": "rejeitar", "motivo": "nao"}), config)["messages"]
    assert [m.type for m in msgs] == ["human", "ai", "tool"]
