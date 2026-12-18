"""O mesmo agente, com as pecas prontas do LangChain: create_agent + HumanInTheLoopMiddleware.

Roda com chave. Compare o resultado e o codigo com o seu montar_agente (TODO 3).

Uso: uv run python experimentos/pronto.py "RN-6305 travou meu pedido. Abra um chamado para a equipe certa."
"""

import sys

from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from agente_pesquisa.ferramentas import ESTADO, SENSIVEIS, Sistema, criar_acoes
from agente_pesquisa.montagem import SYSTEM_AGENTE, criar_busca_real, criar_llm

sys.stdout.reconfigure(errors="replace")

agente = create_agent(
    criar_llm(),
    [criar_busca_real(), *criar_acoes(Sistema(ESTADO / "acoes-pronto.jsonl"))],
    system_prompt=SYSTEM_AGENTE,
    checkpointer=InMemorySaver(),
    middleware=[HumanInTheLoopMiddleware(interrupt_on={nome: True for nome in SENSIVEIS})],
)

config = {"configurable": {"thread_id": "1"}}
saida = agente.invoke({"messages": [HumanMessage(sys.argv[1])]}, config)
while saida.get("__interrupt__"):
    # O middleware junta TODAS as acoes da mensagem num interrupt so, e espera uma decisao por acao.
    pedido = saida["__interrupt__"][0].value
    decisoes = []
    for acao in pedido["action_requests"]:
        print(f"\nACAO PROPOSTA: {acao['name']} {acao['args']}")
        if input("[a]provar ou [r]ejeitar? ").strip().lower().startswith("a"):
            decisoes.append({"type": "approve"})
        else:
            decisoes.append({"type": "reject", "message": input("motivo: ")})
    saida = agente.invoke(Command(resume={"decisions": decisoes}), config)

for m in saida["messages"]:
    for p in getattr(m, "tool_calls", []) or []:
        print(f"  pediu {p['name']}({p['args']})", file=sys.stderr)
print(f"\n{saida['messages'][-1].content}")
