"""De onde vem cada tool do agente, e quais precisam de aprovacao.

O agente do modulo 9 tinha a busca como uma funcao Python. Aqui a busca vem do servidor MCP:
o agente nao sabe (nem precisa saber) que do outro lado tem TypeScript, uma ponte HTTP e o
RAG do modulo 6. Para ele, e so mais uma BaseTool.
"""

import os
from collections.abc import Sequence
from pathlib import Path

from langchain_core.tools import BaseTool

PASTA_TS = Path(__file__).parents[3] / "ts"
URL_MCP = os.getenv("MCP_URL", "http://127.0.0.1:3010/mcp")
TOKEN = os.getenv("MCP_TOKEN", "dev-rota-norte")


def conexao(modo: str) -> dict:
    """Como o langchain-mcp-adapters chega ao servidor.

    stdio: ele INICIA o servidor como processo filho (o mesmo que o Claude Desktop faz).
    http:  o servidor ja esta rodando (node src/http.ts); manda o token em cada requisicao.
    """
    if modo == "stdio":
        return {"transport": "stdio", "command": "node", "args": [str(PASTA_TS / "src" / "stdio.ts")]}
    return {"transport": "streamable_http", "url": URL_MCP, "headers": {"Authorization": f"Bearer {TOKEN}"}}


def sensiveis(ferramentas: Sequence[BaseTool]) -> frozenset[str]:
    """Quais tools passam pela aprovacao humana: TODA a que nao declarou `readOnlyHint: True`.

    No modulo 9 a lista SENSIVEIS era escrita a mao. Aqui as tools vem de um servidor MCP e podem
    mudar sem ninguem mexer no agente, entao a lista sai das anotacoes do servidor, que o
    langchain-mcp-adapters coloca em `ferramenta.metadata` (um dict, ou None nas tools locais).

    Negar por padrao: tool nova, sem anotacao, pede aprovacao ate alguem dizer o contrario. O erro
    barato (pedir a toa) fica no lugar do caro (agir sem ninguem ver).

    O limite disso: a anotacao e o SERVIDOR falando dele mesmo. So vale para servidor em que voce
    confia; para os outros, a lista do que roda sem pedir tem que ser sua (README, "Para revisar").
    """
    # `is not True` e nao `not`: o texto "true" ou o numero 1 nao contam como declaracao.
    return frozenset(f.name for f in ferramentas if (f.metadata or {}).get("readOnlyHint") is not True)
