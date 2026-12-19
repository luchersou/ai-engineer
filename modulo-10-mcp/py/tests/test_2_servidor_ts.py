"""O agente Python conversando com o servidor TypeScript de verdade, por stdio.

Depende dos TODOs 1 e 2 do lado TS (a tool e os resources). Precisa do Node e de `npm install`
em ../ts; sem isso, e pulado. A ponte NAO precisa estar no ar: a busca falha, e a falha tem que
voltar como erro de tool, legivel, e nao derrubar a sessao.
"""

import shutil

import pytest
from falsos import tools_de
from langchain_mcp_adapters.client import MultiServerMCPClient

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


async def test_ponte_fora_do_ar_vira_erro_legivel():
    async with tools_de(SEM_PONTE) as tools:
        resposta = await tools[0].ainvoke({"consulta": "Prisma"})
        assert "A busca falhou" in str(resposta)


async def test_resources_do_typescript():
    cliente = MultiServerMCPClient({"rota-norte": SEM_PONTE})
    async with cliente.session("rota-norte") as sessao:
        templates = await sessao.list_resource_templates()
        assert [t.uriTemplate for t in templates.resourceTemplates] == ["documento://{nome}"]
