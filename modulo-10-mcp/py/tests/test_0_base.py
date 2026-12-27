"""A base: a ponte HTTP, as conexoes e o adaptador MCP -> LangChain."""

from types import SimpleNamespace as NS

import pytest
from falsos import servidor_falso, tools_de
from fastapi.testclient import TestClient

from agente_mcp.ferramentas import PASTA_TS, conexao
from ponte.app import criar_app


@pytest.fixture
def ponte():
    consultas = []

    def buscar(consulta, k):
        consultas.append((consulta, k))
        return [NS(referencia="equipes.md, Prisma", texto="Liderada por Marcos.")][:k]

    return TestClient(criar_app(buscar, {"equipes.md": "# Equipes", "beneficios.html": "# Beneficios"})), consultas


def test_ponte_busca(ponte):
    cliente, consultas = ponte
    assert cliente.get("/buscar", params={"consulta": "Prisma", "k": 2}).json() == [
        {"referencia": "equipes.md, Prisma", "texto": "Liderada por Marcos."}
    ]
    assert consultas == [("Prisma", 2)]
    assert cliente.get("/buscar", params={"consulta": "x", "k": 50}).status_code == 422  # k vai de 1 a 10


def test_ponte_documentos(ponte):
    cliente, _ = ponte
    assert cliente.get("/documentos").json() == ["beneficios.html", "equipes.md"]
    assert cliente.get("/documentos/equipes.md").text == "# Equipes"
    assert cliente.get("/documentos/nao-existe.md").status_code == 404


def test_conexoes():
    assert conexao("stdio")["args"] == [str(PASTA_TS / "src" / "stdio.ts")]
    http = conexao("http")
    assert http["transport"] == "streamable_http"
    assert http["headers"]["Authorization"].startswith("Bearer ")


async def test_adaptador_traz_tools_e_anotacoes():
    """As anotacoes do servidor chegam em `metadata`. A funcao `sensiveis` usa isso."""
    async with tools_de(servidor_falso()) as tools:
        por_nome = {t.name: t for t in tools}
        assert sorted(por_nome) == ["apagar", "consultar", "sem_anotacao"]
        assert por_nome["consultar"].metadata["readOnlyHint"] is True
        assert por_nome["apagar"].metadata["destructiveHint"] is True
        # O resultado vem como blocos de conteudo do MCP (texto, imagem...), nao como uma string.
        [bloco] = await por_nome["consultar"].ainvoke({"termo": "Prisma"})
        assert (bloco["type"], bloco["text"]) == ("text", "achei Prisma")
