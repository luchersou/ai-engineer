"""O agente inteiro, com modelo falso: pesquisa, aprovacao, memoria e persistencia."""

from falsos import SENSIVEIS, ModeloFalso, ferramentas_falsas, pede
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from agente_pesquisa.agente import montar_agente

CONFIG = {"configurable": {"thread_id": "t"}}


def agente(roteiro, checkpointer=None):
    ferramentas, chamadas = ferramentas_falsas()
    llm = ModeloFalso(roteiro=roteiro)
    return montar_agente(llm, ferramentas, SENSIVEIS, "sys", checkpointer or InMemorySaver()), llm, chamadas


def test_pesquisa_sem_pedir_licenca():
    grafo, _, chamadas = agente([pede(("buscar_documentos", {"consulta": "Cofre"})), AIMessage("E a Prisma.")])
    saida = grafo.invoke({"messages": [HumanMessage("quem cuida do Cofre?")]}, CONFIG)
    assert chamadas == [("buscar_documentos", "Cofre")]
    assert saida["messages"][-1].content == "E a Prisma."
    assert [m.type for m in saida["messages"]] == ["human", "ai", "tool", "ai"]


def test_acao_espera_a_pessoa():
    roteiro = [pede(("abrir_chamado", {"equipe": "Prisma", "titulo": "t"})), AIMessage("Aberto.")]
    grafo, _, chamadas = agente(roteiro)
    saida = grafo.invoke({"messages": [HumanMessage("abra")]}, CONFIG)
    assert "__interrupt__" in saida and chamadas == []
    assert grafo.get_state(CONFIG).next == ("aprovar",)
    grafo.invoke(Command(resume={"decisao": "aprovar"}), CONFIG)
    assert chamadas == [("abrir_chamado", "Prisma", "t")]


def test_rejeicao_volta_para_o_modelo_sem_agir():
    roteiro = [pede(("abrir_chamado", {"equipe": "Prisma", "titulo": "t"})), AIMessage("Ok, nao abri.")]
    grafo, llm, chamadas = agente(roteiro)
    grafo.invoke({"messages": [HumanMessage("abra")]}, CONFIG)
    saida = grafo.invoke(Command(resume={"decisao": "rejeitar", "motivo": "ja abri"}), CONFIG)
    assert chamadas == []
    assert "ja abri" in llm.recebidos[-1][-1].content  # o modelo leu o motivo
    assert saida["messages"][-1].content == "Ok, nao abri."


def test_mesma_thread_lembra_da_conversa():
    grafo, llm, _ = agente([AIMessage("Oi, Ana."), AIMessage("Voce e a Ana.")])
    grafo.invoke({"messages": [HumanMessage("sou a Ana")]}, CONFIG)
    grafo.invoke({"messages": [HumanMessage("quem sou eu?")]}, CONFIG)
    assert [m.content for m in llm.recebidos[-1][1:]] == ["sou a Ana", "Oi, Ana.", "quem sou eu?"]


def test_sqlite_sobrevive_ao_programa_fechar(tmp_path):
    banco = str(tmp_path / "conversas.sqlite")
    roteiro = [pede(("abrir_chamado", {"equipe": "Prisma", "titulo": "t"})), AIMessage("Aberto.")]
    with SqliteSaver.from_conn_string(banco) as cp:
        grafo, _, _ = agente(roteiro[:1], cp)
        grafo.invoke({"messages": [HumanMessage("abra")]}, CONFIG)
    # "outro processo": grafo novo, mesmo arquivo
    with SqliteSaver.from_conn_string(banco) as cp:
        grafo, _, chamadas = agente(roteiro[1:], cp)
        assert grafo.get_state(CONFIG).next == ("aprovar",)
        saida = grafo.invoke(Command(resume={"decisao": "aprovar"}), CONFIG)
    assert chamadas == [("abrir_chamado", "Prisma", "t")]
    assert saida["messages"][-1].content == "Aberto."
