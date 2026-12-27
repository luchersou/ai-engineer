# AI Engineer Lab

Dezesseis módulos, do primeiro prompt ao deploy. Cada pasta é um mini-projeto independente, com o código completo, testes e números medidos. O objetivo é revisar código do jeito que ele vai para produção e entender o porquê de cada decisão.

| Módulo | Entregável |
|---|---|
| [0 - Fundamentos de LLM](modulo-00-fundamentos/README.md) | CLI que compara provedores |
| [1 - Saídas estruturadas](modulo-01-saidas-estruturadas/README.md) | Texto livre para JSON validado |
| [2 - Tool calling](modulo-02-tool-calling/README.md) | Agente sem framework, com 3 tools |
| [3 - Embeddings e bancos vetoriais](modulo-03-embeddings/README.md) | Busca semântica com pgvector |
| [4 - RAG básico](modulo-04-rag-basico/README.md) | Chat com documentos, com citação de fontes |
| [5 - RAG intermediário](modulo-05-rag-intermediario/README.md) | O mesmo chat, com melhorias medidas |
| [6 - RAG avançado](modulo-06-rag-avancado/README.md) | Pipeline com grafo, imagens e autocrítica, e um agente de busca |
| [7 - Evals](modulo-07-evals/README.md) | Suíte de evals dos módulos 4 a 6, com portão no CI |
| [8 - LangChain](modulo-08-langchain/README.md) | O RAG do módulo 5 refeito com LCEL, com os mesmos números |
| [9 - LangGraph](modulo-09-langgraph/README.md) | Agente de pesquisa com aprovação humana antes de agir |
| [10 - MCP](modulo-10-mcp/README.md) | Servidor MCP com o RAG, dois clientes e o agente usando o servidor |
| [11 - Memória e contexto](modulo-11-memoria/README.md) | Chatbot que lembra da pessoa entre sessões, com contexto montado para o cache |
| [12 - Observabilidade e produção](modulo-12-producao/README.md) | O RAG em produção local: API com streaming, fallback, cache semântico, rate limit, métricas no Grafana e traces no Jaeger |
| [13 - Segurança e guardrails](modulo-13-seguranca/README.md) | Red team com 10 ataques (injeção direta e indireta, vazamento, exfiltração) contra o RAG com ferramentas, e 5 camadas de defesa |
| [14 - Deploy na AWS](modulo-14-aws/README.md) | O RAG em Lambda + Bedrock + S3, com infraestrutura em CDK testada sem conta na AWS e deploy opcional |
| [15 - Fine-tuning](modulo-15-fine-tuning/README.md) | O embedder do RAG treinado em CPU, completo e com LoRA escrito à mão, comparado com o base; dataset de instrução com máscara da perda |

## Como estudar

1. Leia o "Conceito" do README do módulo.
2. Siga a tabela "O que foi feito" e abra cada arquivo. Os comentários explicam as decisões, não a sintaxe.
3. Leia os testes ao lado do código: cada um mostra um caso que quebraria uma versão mais simples.
4. Leia "Para revisar": perguntas com as respostas medidas. Tente responder antes de ler.
5. Rode os experimentos. A maioria não precisa de chave. O que depende de API paga ou da AWS está marcado como **não medido**.

Os testes usam clientes falsos, então não precisam de chave nem gastam dinheiro.
Do módulo 3 em diante, alguns precisam do Docker ligado; sem ele, são pulados com um aviso.
O módulo 10 tem uma parte em TypeScript: lá os testes são `npm test`, dentro de `ts/` (Node 24 ou mais novo).

## Credenciais

Anthropic: `ant auth login` (login pelo navegador, o SDK encontra sozinho) ou `ANTHROPIC_API_KEY`.
OpenAI e Gemini: só por chave.

Para usar chaves, copie `.env.example` para `.env`, preencha e rode com `uv run --env-file ../.env ...`.
Deixe só as linhas que for usar: uma variável vazia pode esconder o login do `ant`.
