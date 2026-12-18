from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph import END

from agente_pesquisa.supervisor import Decisao, supervisionar


def decisor(*decisoes):
    vistas = []
    fila = list(decisoes)

    def decidir(messages):
        vistas.append(messages)
        return fila.pop(0)

    return decidir, vistas


ESTADO = {"messages": [HumanMessage("RN-6305 travou, abra um chamado")], "rodadas": 0}


def test_delega_com_a_tarefa_como_pedido():
    decidir, vistas = decisor(Decisao(proximo="pesquisador", mensagem="Ache a equipe do RN-6305"))
    c = supervisionar(ESTADO, decidir)
    assert c.goto == "pesquisador"
    (tarefa,) = c.update["messages"]
    assert isinstance(tarefa, HumanMessage) and tarefa.name == "supervisor"
    assert tarefa.content == "Ache a equipe do RN-6305"
    assert c.update["rodadas"] == 1
    assert vistas == [ESTADO["messages"]]


def test_fim_vira_a_resposta_final():
    decidir, _ = decisor(Decisao(proximo="fim", mensagem="Chamado CH-0001 aberto [equipes.md]"))
    c = supervisionar({**ESTADO, "rodadas": 3}, decidir)
    assert c.goto == END
    (final,) = c.update["messages"]
    assert isinstance(final, AIMessage) and final.content.startswith("Chamado CH-0001")


def test_limite_de_rodadas_nem_chama_o_modelo():
    decidir, vistas = decisor()
    c = supervisionar({**ESTADO, "rodadas": 6}, decidir, max_rodadas=6)
    assert c.goto == END and vistas == []
    assert isinstance(c.update["messages"][0], AIMessage)


def test_estado_sem_rodadas_comeca_do_zero():
    decidir, _ = decisor(Decisao(proximo="executor", mensagem="abra"))
    assert supervisionar({"messages": ESTADO["messages"]}, decidir).update["rodadas"] == 1
