# AI Engineer Lab

Monorepo de aprendizado. Cada módulo é uma pasta independente com um mini-projeto funcional.
Stack: Python (FastAPI, LangChain/LangGraph) + TypeScript (MCP, Vercel AI SDK).
Infra: Docker, Postgres + pgvector, Ollama, AWS (Bedrock) no final.

## Regras
- O dono do repo aprende revisando: entregar tudo implementado, testado e explicado, sem TODOs nem exercícios.
- O código deve ser do nível que vai para produção. Números nos READMEs são medidos; o que não foi medido é marcado assim.
- Nada de custo por padrão: o caminho principal roda sem chave paga e sem conta na nuvem.
- Explicar o "porquê" de cada decisão de forma curta.
- README de cada módulo: conceito, o que foi feito, como rodar, para revisar (perguntas já respondidas).
- Comparar abordagens com código lado a lado quando fizer sentido.

## Convenções
- Um `pyproject.toml` por módulo, gerenciado com `uv`. Testes: `uv run pytest` dentro do módulo.
- Os testes não chamam APIs pagas: usam clientes falsos. Os que precisam de banco são pulados se o Docker estiver desligado.
- Código e textos em português.
