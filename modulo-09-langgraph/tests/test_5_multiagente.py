"""Supervisor + dois subgrafos, com modelo falso. O interrupt do executor sobe ate o pai."""

from falsos import SENSIVEIS, ModeloFalso, ferramentas_falsas, pede
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from agente_pesquisa.agente import montar_agente
from agente_pesquisa.supervisor import Decisao, montar_supervisor

CONFIG = {"configurable": {"thread_id": "t"}}


def montar(decisoes, roteiro_pesquisador, roteiro_executor):
    (busca, chamado), chamadas = ferramentas_falsas()
    pesquisador = montar_agente(ModeloFalso(roteiro=roteiro_pesquisador), [busca], SENSIVEIS, "p", nome="pesquisador")
    executor = montar_agente(ModeloFalso(roteiro=roteiro_executor), [chamado], SENSIVEIS, "e", nome="executor")
    fila = list(decisoes)
    grafo = montar_supervisor(lambda msgs: fila.pop(0), pesquisador, executor, InMemorySaver())
    return grafo, chamadas


def test_pesquisa_age_com_aprovacao_e_responde():
    grafo, chamadas = montar(
        [
            Decisao(proximo="pesquisador", mensagem="Quem cuida do RN-6305?"),
            Decisao(proximo="executor", mensagem="Abra chamado para a Prisma"),
            Decisao(proximo="fim", mensagem="Aberto o CH-0001 para a Prisma."),
        ],
        [pede(("buscar_documentos", {"consulta": "RN-6305"})), AIMessage("E a Prisma.")],
        [pede(("abrir_chamado", {"equipe": "Prisma", "titulo": "RN-6305"})), AIMessage("CH-0001.")],
    )
    saida = grafo.invoke({"messages": [HumanMessage("RN-6305 travou")], "rodadas": 0}, CONFIG)
    assert saida["__interrupt__"][0].value["tool"] == "abrir_chamado"  # parou dentro do executor
    assert chamadas == [("buscar_documentos", "RN-6305")]

    saida = grafo.invoke(Command(resume={"decisao": "aprovar"}), CONFIG)
    assert chamadas[-1] == ("abrir_chamado", "Prisma", "RN-6305")
    assert saida["messages"][-1].content == "Aberto o CH-0001 para a Prisma."
    assert saida["rodadas"] == 2


def test_cada_especialista_so_tem_as_suas_tools():
    (busca, chamado), _ = ferramentas_falsas()
    llm_p, llm_e = ModeloFalso(), ModeloFalso()
    pesquisador = montar_agente(llm_p, [busca], SENSIVEIS, "p", nome="pesquisador")
    executor = montar_agente(llm_e, [chamado], SENSIVEIS, "e", nome="executor")
    montar_supervisor(lambda msgs: None, pesquisador, executor)
    assert llm_p.tools == ["buscar_documentos"]  # o pesquisador nao consegue agir
    assert llm_e.tools == ["abrir_chamado"]
