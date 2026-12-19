"""Modelo falso (o mesmo do modulo 9) e um atalho para carregar tools de um servidor MCP."""

import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.tools import load_mcp_tools
from pydantic import Field

SERVIDOR_FALSO = Path(__file__).parent / "servidor_falso.py"


class ModeloFalso(BaseChatModel):
    roteiro: list = Field(default_factory=list)
    recebidos: list = Field(default_factory=list)
    tools: list = Field(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "falso"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs: Any) -> ChatResult:
        self.recebidos.append(messages)
        return ChatResult(generations=[ChatGeneration(message=self.roteiro.pop(0))])

    def bind_tools(self, tools, **kwargs):
        self.tools = [t.name for t in tools]
        return self


def pede(*pedidos: tuple[str, dict], texto: str = "") -> AIMessage:
    return AIMessage(texto, tool_calls=[{"name": n, "args": a, "id": f"c{i}-{n}"} for i, (n, a) in enumerate(pedidos)])


@asynccontextmanager
async def tools_de(conexao: dict):
    """Abre uma sessao MCP e devolve as tools ja convertidas para LangChain."""
    async with MultiServerMCPClient({"s": conexao}).session("s") as sessao:
        yield await load_mcp_tools(sessao)


def servidor_falso() -> dict:
    return {"transport": "stdio", "command": sys.executable, "args": [str(SERVIDOR_FALSO)]}
