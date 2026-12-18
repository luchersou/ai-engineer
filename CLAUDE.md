# AI Engineer Lab

Monorepo de aprendizado. Cada módulo é uma pasta independente com um mini-projeto funcional.
Stack: Python (FastAPI, LangChain/LangGraph) + TypeScript (MCP, Vercel AI SDK).
Infra: Docker, Postgres + pgvector, Ollama, AWS (Bedrock) no final.

## Regras
- O dono do repo está aprendendo: gerar estrutura + TODOs, não implementar tudo de uma vez.
- Não resolver um `TODO` sem que isso seja pedido. Preferir dica a solução.
- Explicar o "porquê" de cada decisão de forma curta.
- README de cada módulo: conceito, o que foi feito, como rodar, o que testar.
- Comparar abordagens com código lado a lado quando fizer sentido.

## Convenções
- Um `pyproject.toml` por módulo, gerenciado com `uv`. Testes: `uv run pytest` dentro do módulo.
- Os testes não chamam APIs pagas: usam clientes falsos. Os que precisam de banco são pulados se o Docker estiver desligado. Testes de TODO pendente falham até o TODO ser feito.
- Código e textos em português.
