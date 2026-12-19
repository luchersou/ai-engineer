"""TODO 6: quem pede aprovacao sai das anotacoes do MCP, negando por padrao."""

from types import SimpleNamespace as NS

from agente_pesquisa.ferramentas import Sistema
from falsos import ModeloFalso, pede, servidor_falso, tools_de
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from agente_mcp.agente import montar
from agente_mcp.ferramentas import sensiveis


def ferramenta(nome, metadata):
    return NS(name=nome, metadata=metadata)


def test_regra():
    ferramentas = [
        ferramenta("le", {"readOnlyHint": True}),
        ferramenta("escreve", {"readOnlyHint": False}),
        ferramenta("so_destrutiva", {"destructiveHint": True}),
        ferramenta("local", None),
        ferramenta("texto", {"readOnlyHint": "true"}),  # nao e True: nao confie
    ]
    assert sensiveis(ferramentas) == {"escreve", "so_destrutiva", "local", "texto"}


async def test_com_tools_de_um_servidor_mcp():
    async with tools_de(servidor_falso()) as tools:
        assert sensiveis(tools) == {"apagar", "sem_anotacao"}


async def test_agente_pesquisa_via_mcp_e_para_antes_de_agir(tmp_path):
    sistema = Sistema(tmp_path / "acoes.jsonl")
    roteiro = [
        pede(("consultar", {"termo": "RN-6305"})),
        pede(("abrir_chamado", {"equipe": "Prisma", "titulo": "t", "descricao": "d", "prioridade": "alta"})),
        AIMessage("Chamado aberto."),
    ]
    config = {"configurable": {"thread_id": "t"}}
    async with tools_de(servidor_falso()) as tools:
        agente, pedir = montar(ModeloFalso(roteiro=roteiro), tools, sistema, InMemorySaver())
        assert pedir == {"apagar", "sem_anotacao", "abrir_chamado", "enviar_mensagem"}

        saida = await agente.ainvoke({"messages": [HumanMessage("RN-6305 travou, abra um chamado")]}, config)
        # A pesquisa (MCP, readOnly) rodou sem pedir; a acao (local) parou.
        assert [m.type for m in saida["messages"]] == ["human", "ai", "tool", "ai"]
        assert "achei RN-6305" in str(saida["messages"][2].content)
        [pausa] = saida["__interrupt__"]
        assert [p["name"] for p in pausa.value["action_requests"]] == ["abrir_chamado"]
        assert sistema.listar() == []

        await agente.ainvoke(Command(resume={"decisions": [{"type": "approve"}]}), config)
        assert [a["equipe"] for a in sistema.listar()] == ["Prisma"]
