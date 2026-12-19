"""Um servidor MCP em Python (FastMCP), com tres tools de anotacoes diferentes.

Compare com o servidor TypeScript: outro SDK, outra linguagem, o mesmo protocolo.
"""

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

mcp = FastMCP("falso")


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True))
def consultar(termo: str) -> str:
    """So le."""
    return f"achei {termo}"


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True))
def apagar(id: str) -> str:
    """Apaga um registro."""
    return f"apaguei {id}"


@mcp.tool()
def sem_anotacao(x: str) -> str:
    """Ninguem disse o que esta faz."""
    return x


if __name__ == "__main__":
    mcp.run()
