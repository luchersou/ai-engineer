"""A base: tools, sistema falso, nos e o agente pronto do LangChain."""

from types import SimpleNamespace as NS

from falsos import SENSIVEIS, ModeloFalso, ferramentas_falsas, pede
from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from agente_pesquisa.agente import no_ferramentas, no_modelo
from agente_pesquisa.ferramentas import SENSIVEIS as SENSIVEIS_DE_VERDADE
from agente_pesquisa.ferramentas import Sistema, criar_acoes, criar_busca
from agente_pesquisa.supervisor import Decisao, criar_decisor


def test_busca_formata_com_a_origem():
    busca = criar_busca(lambda c: [NS(referencia="equipes.md, Prisma", texto="Liderada por Marcos.")])
    assert busca.invoke({"consulta": "Prisma"}) == "[equipes.md, Prisma]\nLiderada por Marcos."
    assert criar_busca(lambda c: []).invoke({"consulta": "x"}) == "Nada encontrado."


def test_acoes_gravam_no_sistema_falso(tmp_path):
    sistema = Sistema(tmp_path / "acoes.jsonl")
    chamado, mensagem = criar_acoes(sistema)
    assert chamado.invoke({"equipe": "Prisma", "titulo": "t", "descricao": "d", "prioridade": "alta"}) == (
        "Chamado CH-0001 aberto para a equipe Prisma."
    )
    assert mensagem.invoke({"para": "Livia", "assunto": "a", "texto": "t"}) == "Mensagem 2 enviada para Livia."
    assert [a["tipo"] for a in sistema.listar()] == ["chamado", "mensagem"]


def test_toda_acao_pede_aprovacao(tmp_path):
    """Esquecer uma acao em SENSIVEIS nao da erro nenhum: ela so roda sem ninguem ver."""
    acoes = criar_acoes(Sistema(tmp_path / "acoes.jsonl"))
    assert {a.name for a in acoes} <= SENSIVEIS_DE_VERDADE


def test_no_modelo_manda_system_e_conversa():
    llm = ModeloFalso(roteiro=[AIMessage("oi")])
    ferramentas, _ = ferramentas_falsas()
    saida = no_modelo(llm, ferramentas, "seja breve")({"messages": [HumanMessage("ola")]})
    assert saida["messages"][0].content == "oi"
    assert [m.type for m in llm.recebidos[0]] == ["system", "human"]
    assert llm.tools == ["buscar_documentos", "abrir_chamado"]


def test_no_ferramentas_pula_quem_ja_tem_resposta_e_devolve_erro():
    ferramentas, chamadas = ferramentas_falsas()
    ia = pede(("buscar_documentos", {"consulta": "a"}), ("abrir_chamado", {"equipe": "X", "titulo": "t"}),
              ("buscar_documentos", {}))
    rejeitado = ToolMessage("Rejeitado", tool_call_id=ia.tool_calls[1]["id"])
    saida = no_ferramentas(ferramentas)({"messages": [HumanMessage("?"), ia, rejeitado]})["messages"]
    assert chamadas == [("buscar_documentos", "a")]
    assert [m.status for m in saida] == ["success", "error"]  # args faltando: erro volta ao modelo


def test_decisor_estruturado():
    llm = ModeloFalso(roteiro=[Decisao(proximo="pesquisador", mensagem="ache a equipe")])
    assert criar_decisor(llm)([HumanMessage("?")]).proximo == "pesquisador"


def test_o_agente_pronto_do_langchain_tambem_para_para_aprovar():
    """O mesmo agente, em 6 linhas: create_agent + middleware. Compare com o montar_agente."""
    ferramentas, chamadas = ferramentas_falsas()
    llm = ModeloFalso(roteiro=[pede(("abrir_chamado", {"equipe": "Prisma", "titulo": "t"})), AIMessage("feito")])
    agente = create_agent(
        llm, ferramentas, checkpointer=InMemorySaver(),
        middleware=[HumanInTheLoopMiddleware(interrupt_on={"abrir_chamado": True})],
    )
    config = {"configurable": {"thread_id": "1"}}
    agente.invoke({"messages": [HumanMessage("abra")]}, config)
    assert chamadas == []  # parou antes de agir
    agente.invoke(Command(resume={"decisions": [{"type": "approve"}]}), config)
    assert chamadas == [("abrir_chamado", "Prisma", "t")]
