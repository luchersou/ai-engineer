# AI Engineer Lab

| Módulo | Entregável | Estado |
|---|---|---|
| [0 - Fundamentos de LLM](modulo-00-fundamentos/README.md) | CLI que compara provedores | TODOs abertos |
| [1 - Saídas estruturadas](modulo-01-saidas-estruturadas/README.md) | Texto livre para JSON validado | TODOs abertos |
| [2 - Tool calling](modulo-02-tool-calling/README.md) | Agente sem framework, com 3 tools | TODOs abertos |
| [3 - Embeddings e bancos vetoriais](modulo-03-embeddings/README.md) | Busca semântica com pgvector | TODOs abertos |
| [4 - RAG básico](modulo-04-rag-basico/README.md) | Chat com documentos, com citação de fontes | TODOs abertos |
| [5 - RAG intermediário](modulo-05-rag-intermediario/README.md) | O mesmo chat, com melhorias medidas | TODOs abertos |
| [6 - RAG avançado](modulo-06-rag-avancado/README.md) | Pipeline com grafo, imagens e autocrítica, e um agente de busca | TODOs abertos |
| [7 - Evals](modulo-07-evals/README.md) | Suíte de evals dos módulos 4 a 6, com portão no CI | TODOs abertos |
| [8 - LangChain](modulo-08-langchain/README.md) | O RAG do módulo 5 refeito com LCEL, com os mesmos números | TODOs abertos |
| [9 - LangGraph](modulo-09-langgraph/README.md) | Agente de pesquisa com aprovação humana antes de agir | TODOs abertos |
| [10 - MCP](modulo-10-mcp/README.md) | Servidor MCP com o RAG, dois clientes e o agente usando o servidor | TODOs abertos |
| [11 - Memória e contexto](modulo-11-memoria/README.md) | Chatbot que lembra da pessoa entre sessões, com contexto montado para o cache | TODOs abertos |
| [12 - Observabilidade e produção](modulo-12-producao/README.md) | O RAG em produção local: API com streaming, fallback, cache semântico, rate limit, métricas no Grafana e traces no Jaeger | TODOs abertos |
| [13 - Segurança e guardrails](modulo-13-seguranca/README.md) | Red team com 9 ataques (injeção direta e indireta, vazamento, exfiltração) contra o RAG com ferramentas, e 5 camadas de defesa | TODOs abertos |
| [14 - Deploy na AWS](modulo-14-aws/README.md) | O RAG em Lambda + Bedrock + S3, com infraestrutura em CDK testada sem conta na AWS e deploy opcional | TODOs abertos |
| [15 - Fine-tuning](modulo-15-fine-tuning/README.md) | O embedder do RAG treinado em CPU, completo e com LoRA escrito à mão, comparado com o base; dataset de instrução com máscara da perda | TODOs abertos |

## Como estudar

1. Leia o README do módulo e rode o que já funciona.
2. Rode `uv run pytest`. Os testes vermelhos são os TODOs.
3. Resolva um TODO por vez, na ordem, até ficar verde.
4. Só então rode contra a API de verdade e faça os experimentos do README.

Os testes usam clientes falsos, então não precisam de chave nem gastam dinheiro.
Do módulo 3 em diante, alguns precisam do Docker ligado; sem ele, são pulados com um aviso.
O módulo 10 tem uma parte em TypeScript: lá os testes são `npm test`, dentro de `ts/` (Node 24 ou mais novo).

## Credenciais

Anthropic: `ant auth login` (login pelo navegador, o SDK encontra sozinho) ou `ANTHROPIC_API_KEY`.
OpenAI e Gemini: só por chave.

Para usar chaves, copie `.env.example` para `.env`, preencha e rode com `uv run --env-file ../.env ...`.
Deixe só as linhas que for usar: uma variável vazia pode esconder o login do `ant`.
