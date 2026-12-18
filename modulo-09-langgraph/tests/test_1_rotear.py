from falsos import SENSIVEIS, pede
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph import END

from agente_pesquisa.agente import rotear


def estado(*msgs):
    return {"messages": [HumanMessage("?"), *msgs]}


def test_sem_tool_termina():
    assert rotear(estado(AIMessage("pronto")), SENSIVEIS) == END


def test_so_pesquisa_vai_direto():
    assert rotear(estado(pede(("buscar_documentos", {"consulta": "x"}))), SENSIVEIS) == "ferramentas"


def test_qualquer_acao_passa_pela_aprovacao():
    ia = pede(("buscar_documentos", {"consulta": "x"}), ("abrir_chamado", {"equipe": "X", "titulo": "t"}))
    assert rotear(estado(ia), SENSIVEIS) == "aprovar"


def test_quem_decide_e_a_lista_de_sensiveis():
    ia = pede(("abrir_chamado", {"equipe": "X", "titulo": "t"}))
    assert rotear(estado(ia), frozenset()) == "ferramentas"
