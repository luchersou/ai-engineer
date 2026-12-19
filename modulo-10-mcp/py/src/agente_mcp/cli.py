"""O agente da Rota Norte usando o servidor MCP. PRONTO.

    uv run agente-mcp "RN-6305 travou meu pedido. Abra um chamado para a equipe certa."
    uv run agente-mcp --http "Quem atende a Autopecas Sul?"     # servidor http ja rodando

Precisa da ponte no ar (uv run ponte, em outro terminal) e de credencial da Anthropic.
"""

import argparse
import asyncio
import json
import sys

from agente_pesquisa.ferramentas import Sistema
from agente_pesquisa.montagem import criar_llm
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.tools import load_mcp_tools
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from .agente import montar
from .ferramentas import conexao


def _curto(texto, n: int = 160) -> str:
    texto = " ".join(str(texto).split())
    return texto if len(texto) <= n else texto[:n] + "..."


def decidir(pedido: dict) -> dict:
    """Pergunta no terminal. Devolve uma decisao do HumanInTheLoopMiddleware."""
    print(f"\nO agente quer executar {pedido['name']}:", file=sys.stderr)
    print(json.dumps(pedido["args"], ensure_ascii=False, indent=2), file=sys.stderr)
    resposta = input("Aprovar? [s]im / [n]ao (com motivo): ").strip()
    if resposta.lower() in ("s", "sim", ""):
        return {"type": "approve"}
    motivo = resposta[1:].strip(" :-") if resposta.lower().startswith("n") else resposta
    return {"type": "reject", "message": motivo or "A pessoa rejeitou."}


async def rodar(pergunta: str, modo: str) -> None:
    cliente = MultiServerMCPClient({"rota-norte": conexao(modo)})
    # Uma sessao aberta durante a conversa toda. Sem isso, o adaptador abre uma sessao (e, em
    # stdio, um processo novo) a cada chamada de tool.
    async with cliente.session("rota-norte") as sessao:
        ferramentas_mcp = await load_mcp_tools(sessao)
        agente, pedir_aprovacao = montar(criar_llm(), ferramentas_mcp, Sistema(), InMemorySaver())
        print(f"tools do MCP: {[f.name for f in ferramentas_mcp]}", file=sys.stderr)
        print(f"pedem aprovacao: {sorted(pedir_aprovacao)}\n", file=sys.stderr)

        config = {"configurable": {"thread_id": "mcp"}}
        entrada = {"messages": [HumanMessage(pergunta)]}
        while True:
            pendentes = []
            async for passo in agente.astream(entrada, config, stream_mode="updates"):
                for no, mudanca in passo.items():
                    if no == "__interrupt__":
                        pendentes += list(mudanca)
                        continue
                    for m in (mudanca or {}).get("messages", []):
                        if isinstance(m, AIMessage) and m.tool_calls:
                            for p in m.tool_calls:
                                print(f"  pede {p['name']}({_curto(json.dumps(p['args'], ensure_ascii=False), 120)})",
                                      file=sys.stderr)
                        elif isinstance(m, ToolMessage):
                            print(f"  {m.name} -> {_curto(m.content)}", file=sys.stderr)
            if not pendentes:
                break
            decisoes = [decidir(p) for p in pendentes[0].value["action_requests"]]
            entrada = Command(resume={"decisions": decisoes})

        final = agente.get_state(config).values["messages"][-1]
        print("\n" + (final.text if hasattr(final, "text") else str(final.content)))


def main() -> None:
    parser = argparse.ArgumentParser(description="Agente da Rota Norte com a busca via MCP")
    parser.add_argument("pergunta", nargs="+")
    parser.add_argument("--http", action="store_true", help="usar o servidor http (node src/http.ts) em vez de stdio")
    args = parser.parse_args()
    asyncio.run(rodar(" ".join(args.pergunta), "http" if args.http else "stdio"))
