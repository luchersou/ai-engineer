"""O agente Python conversando com o servidor TypeScript de verdade, por stdio.

Precisa do Node e de `npm install`
em ../ts; sem isso, e pulado. A ponte NAO precisa estar no ar: a busca falha, e a falha tem que
voltar como erro de tool, legivel, e nao derrubar a sessao.
"""

import shutil

import pytest
from agente_pesquisa.ferramentas import Sistema
from falsos import ModeloFalso, pede, tools_de
from langchain_core.messages import AIMessage, HumanMessage
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from agente_mcp.agente import montar
from agente_mcp.ferramentas import PASTA_TS, conexao, sensiveis

pytestmark = pytest.mark.skipif(
    not shutil.which("node") or not (PASTA_TS / "node_modules").exists(),
    reason="precisa do Node e de `npm install` em modulo-10-mcp/ts",
)

# O SDK Python junta este env com o basico (PATH etc.). Porta 9: ninguem escuta, a ponte "caiu".
SEM_PONTE = {**conexao("stdio"), "env": {"PONTE_URL": "http://127.0.0.1:9"}}


async def test_python_ve_a_tool_do_typescript_como_so_leitura():
    async with tools_de(SEM_PONTE) as tools:
        assert [t.name for t in tools] == ["buscar_documentos"]
        assert sensiveis(tools) == frozenset()


async def test_acao_do_servidor_pede_aprovacao_e_substitui_a_local(tmp_path):
    env = {**SEM_PONTE["env"], "MCP_ACOES": "1", "MCP_CHAMADOS": str(tmp_path / "chamados.jsonl")}
    sistema = Sistema(tmp_path / "acoes.jsonl")
    chamado = {"equipe": "Prisma", "titulo": "RN-6305", "descricao": "travou", "prioridade": "alta"}
    llm = ModeloFalso(roteiro=[pede(("abrir_chamado", chamado)), AIMessage("Aberto.")])
    config = {"configurable": {"thread_id": "t"}}
    async with tools_de({**SEM_PONTE, "env": env}) as tools:
        agente, pedir = montar(llm, tools, sistema, InMemorySaver())
        assert pedir == {"abrir_chamado", "enviar_mensagem"}

        await agente.ainvoke({"messages": [HumanMessage("abra um chamado")]}, config)
        assert not (tmp_path / "chamados.jsonl").exists()  # parou antes de agir

        await agente.ainvoke(Command(resume={"decisions": [{"type": "approve"}]}), config)
        assert llm.tools.count("abrir_chamado") == 1
        assert "CH-0001" in (tmp_path / "chamados.jsonl").read_text(encoding="utf-8")  # gravou no servidor
        assert sistema.listar() == []  # e nao no agente


async def test_ponte_fora_do_ar_vira_erro_legivel():
    async with tools_de(SEM_PONTE) as tools:
        resposta = await tools[0].ainvoke({"consulta": "Prisma"})
        assert "A busca falhou" in str(resposta)


async def test_resources_do_typescript():
    cliente = MultiServerMCPClient({"rota-norte": SEM_PONTE})
    async with cliente.session("rota-norte") as sessao:
        templates = await sessao.list_resource_templates()
        assert [t.uriTemplate for t in templates.resourceTemplates] == ["documento://{nome}"]
