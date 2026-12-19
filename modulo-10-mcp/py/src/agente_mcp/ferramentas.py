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
    """PRONTO. Como o langchain-mcp-adapters chega ao servidor.

    stdio: ele INICIA o servidor como processo filho (o mesmo que o Claude Desktop faz).
    http:  o servidor ja esta rodando (node src/http.ts); manda o token em cada requisicao.
    """
    if modo == "stdio":
        return {"transport": "stdio", "command": "node", "args": [str(PASTA_TS / "src" / "stdio.ts")]}
    return {"transport": "streamable_http", "url": URL_MCP, "headers": {"Authorization": f"Bearer {TOKEN}"}}


def sensiveis(ferramentas: Sequence[BaseTool]) -> frozenset[str]:
    """TODO 6: quais tools passam pela aprovacao humana.

    No modulo 9 a lista SENSIVEIS era escrita a mao, e esquecer uma tool nela era o bug mais caro
    do modulo. Agora as tools vem de um servidor MCP, e podem mudar sem voce mexer no agente.
    Escrever a lista a mao deixa de funcionar.

    O MCP tem um jeito do servidor DIZER o que a tool faz: as anotacoes (readOnlyHint,
    destructiveHint, idempotentHint, openWorldHint). O langchain-mcp-adapters as coloca em
    `ferramenta.metadata` (um dict, ou None).

    Regra: sensivel e TODA tool que nao declarou `readOnlyHint: True`. Ou seja:
      - readOnlyHint True: pode rodar sem pedir;
      - readOnlyHint False, ausente, ou metadata None (as tools locais do modulo 9): sensivel.

    Isso e "negar por padrao": uma tool nova, sem anotacao, pede aprovacao ate alguem dizer o
    contrario. O erro barato (pedir aprovacao a toa) fica no lugar do caro (agir sem ninguem ver).

    Pense antes de seguir: a anotacao e o SERVIDOR falando dele mesmo. Voce confiaria nela num
    servidor que nao e seu? (README, "O que testar", item 6.)
    """
    raise NotImplementedError("TODO 6: sensiveis")
