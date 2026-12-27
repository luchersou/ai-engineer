# Módulo 8: LangChain

O RAG do módulo 5, refeito com LangChain. Mesmos documentos, mesmas perguntas, mesma régua. O objetivo não é só aprender o framework: é ver, peça por peça, o que ele dá e o que ele cobra, comparando com o código dos módulos anteriores.

Os documentos e as perguntas são lidos direto da pasta do módulo 5. Nada foi copiado.

## Conceito

### Tudo é um Runnable

A ideia central do LangChain moderno é uma interface só, a `Runnable`. Prompt, modelo, parser, retriever, e qualquer função que você embrulhar: todos têm os mesmos métodos.

| Método | O que faz |
|---|---|
| `invoke(x)` | Roda com uma entrada |
| `batch([x, y])` | Roda várias, em paralelo (threads) |
| `stream(x)` | Devolve pedaços conforme saem |
| `ainvoke`, `abatch`... | As mesmas, assíncronas |
| `a \| b` | A saída de `a` vira a entrada de `b` (isto é o **LCEL**) |

Como todos têm a mesma interface, compor é encaixar. Três atalhos aparecem o tempo todo:

```python
{"fontes": buscador, "pergunta": RunnablePassthrough()}   # dict vira RunnableParallel: os dois ramos recebem a mesma entrada
RunnablePassthrough.assign(fontes=...)                    # acrescenta uma chave ao dict que entrou
cadeia | (lambda x: x[:4])                                # função comum vira RunnableLambda sozinha
```

### Do módulo 5 para cá

| Módulo 5 (na unha) | LangChain | Onde |
|---|---|---|
| `Documento`, `Trecho` (dataclasses) | `Document`: `page_content` + `metadata` livre | todo lugar |
| `ler_documentos()` | `BaseLoader.lazy_load()` | [leitores.py](src/rag_lc/leitores.py) |
| `chunk_por_estrutura` | `MarkdownHeaderTextSplitter` + `RecursiveCharacterTextSplitter` | [corte.py](src/rag_lc/corte.py) |
| `BM25` | `BaseRetriever` sobre `rank_bm25` | [lexica.py](src/rag_lc/lexica.py) |
| `reordenar` | `BaseDocumentCompressor` | [modelos.py](src/rag_lc/modelos.py) |
| `responder` | `PROMPT \| llm \| StrOutputParser()` | [cadeia.py](src/rag_lc/cadeia.py) |
| `buscar_com_variacoes` | `buscador.batch(...)` + RRF | [consulta.py](src/rag_lc/consulta.py) |
| `Embedder` | `Embeddings` (2 métodos) | [modelos.py](src/rag_lc/modelos.py) |
| vetores + `top_k` com filtro | `InMemoryVectorStore` + `filter=` | pronto |
| `rrf` | `EnsembleRetriever` | pronto |
| JSON schema na mão | `with_structured_output(Pydantic)` | pronto |
| histórico como texto | `MessagesPlaceholder` | pronto |

### Lado a lado

**Gerar a resposta.** No módulo 5:

```python
def responder(cliente, pergunta, trechos):
    if not trechos:
        return Resposta(NAO_SEI)
    fontes = "\n".join(f'<fonte id="{i}" ...>' for i, t in enumerate(trechos, 1))
    texto = chamar(cliente, system=SYSTEM, mensagem=f"<fontes>\n{fontes}\n</fontes>\n\nPergunta: {pergunta}").texto
    ...
```

Em LCEL, a cadeia é um valor, não uma função:

```python
cadeia = (
    RunnablePassthrough.assign(fontes=itemgetter("pergunta") | buscador)
    .assign(resposta=formatar | PROMPT | llm | StrOutputParser())
)
cadeia.invoke({"pergunta": "..."})        # ou .batch([...]), ou .stream(...)
```

O ganho não é ter menos linhas. É que `batch`, `stream`, versão assíncrona e tracing vêm de graça para a cadeia inteira.

**Saída estruturada.** No módulo 5, o JSON schema era escrito à mão e o `json.loads` também. Aqui:

```python
class Variacoes(BaseModel):
    perguntas: list[str]

VARIACOES | llm.with_structured_output(Variacoes, method="json_schema") | (lambda v: v.perguntas)
```

**O funil.** Compare [busca.py](src/rag_lc/busca.py) com `modulo-05-rag-intermediario/src/rag/buscador.py`. A `Config` é a mesma, e as etapas também: filtro, híbrida, rerank. A diferença é que o funil inteiro é um `Runnable[str, list[Document]]`, que encaixa em qualquer cadeia.

### Pegadinhas que este módulo encontrou

Cada uma delas mudaria o resultado **sem dar erro**:

| Pegadinha | Onde está tratada |
|---|---|
| `langchain-community` está sendo descontinuado. `BM25Retriever`, `FastEmbedEmbeddings` e os loaders de PDF moram lá | Não usamos: [modelos.py](src/rag_lc/modelos.py), [lexica.py](src/rag_lc/lexica.py) |
| O `BM25Retriever` pronto tokeniza com `text.split()`: "Creche?" não acha "creche" | `tokenizar` do módulo 5 |
| O `EnsembleRetriever` deduplica pelo **texto**: o mesmo parágrafo do manual de 2023 e do atual viram um só | `id_key="id"` e `_numerar` em [corte.py](src/rag_lc/corte.py) |
| O `EnsembleRetriever` devolve a **união** das listas, até o dobro do pedido | corte depois dele, em `busca.py` |
| O BM25 não tem filtro | só recebe os trechos que passam |
| Cada vector store tem o seu formato de filtro: função no InMemory, dict no PGVector | comentário em `busca.py` |
| `with_structured_output` usa tool calling por padrão, não a saída estruturada nativa | `method="json_schema"` |
| `PyPDFLoader` devolve texto corrido, sem títulos, e o chunking por estrutura precisa deles | leitores do módulo 5, dentro de um `BaseLoader` |
| O splitter não conhece o metadata do documento: perde `vigente` se você não levar junto | [corte.py](src/rag_lc/corte.py) |
| `ContextualCompressionRetriever` só aceita um `BaseRetriever`, não um funil montado com `\|` | `com_rerank`, com `RunnableParallel` |

## O que foi feito

| Arquivo | Interface do LangChain |
|---|---|
| [leitores.py](src/rag_lc/leitores.py) | `BaseLoader.lazy_load`: gerador de `Document` |
| [corte.py](src/rag_lc/corte.py) | Dois splitters em sequência, levando o metadata |
| [lexica.py](src/rag_lc/lexica.py) | `BaseRetriever._get_relevant_documents` |
| [modelos.py](src/rag_lc/modelos.py) | `Embeddings` e `BaseDocumentCompressor.compress_documents` |
| [busca.py](src/rag_lc/busca.py) | O funil inteiro como um `Runnable` |
| [cadeia.py](src/rag_lc/cadeia.py) | LCEL: `assign`, `\|`, `RunnableBranch` |
| [consulta.py](src/rag_lc/consulta.py) | `batch` e `RunnableLambda`: reescrita, multi-query, HyDE |

Leia cada um ao lado do arquivo correspondente do módulo 5 (tabela "Do módulo 5 para cá").

## Como rodar

```bash
uv sync
uv run pytest                                 # ou um arquivo só: tests/test_1_leitor.py
uv run python experimentos/comparar.py        # sem chave; ~2 min em CPU (o reranker é o lento)
uv run --group evals python experimentos/avaliar_com_evals.py   # sem chave; a suíte do módulo 7

uv run rag-lc "o que é RN-5204?" --so-busca   # sem chave
uv run rag-lc "diária de hotel" --so-busca --antigos
```

Com chave (`ant auth login` ou `ANTHROPIC_API_KEY`):

```bash
uv run rag-lc "posso levar minha esposa na viagem?"
uv run rag-lc                                        # chat, com reescrita pelo histórico
uv run rag-lc "quanto gasto com hotel?" --consulta multi    # ou hyde
```

O modelo padrão é o `claude-opus-5-5`. Para gastar menos: `RAG_MODELO=claude-haiku-5-5`.

## Resultados

`experimentos/comparar.py`. As 36 perguntas do módulo 5, com a régua dele:

| Configuração | Acerto@1 | Acerto@4 | Versão | Literal | Paráfrase | Tempo |
|---|---|---|---|---|---|---|
| Baseline (módulo 4) | 56% | 83% | 50% | 38% | 67% | 15 ms |
| + estrutura | 47% | 92% | 30% | 25% | 67% | 13 ms |
| + filtro de vigência | 64% | 92% | 90% | 25% | 67% | 12 ms |
| + híbrida (BM25 + RRF) | 61% | 94% | 90% | 50% | 50% | 14 ms |
| + rerank multilíngue | 100% | 100% | 100% | 100% | 100% | 2461 ms |

**Todas as linhas batem com o README do módulo 5.** A refatoração não mudou o comportamento, e é isso que se quer de uma refatoração.

Mas não bateu de primeira. Na primeira versão, a híbrida deu **69% e 100%**, melhor que o módulo 5. Parecia uma vitória. A causa era um erro meu: sem o reranker, cada lista vinha com 4 trechos antes da fusão, e o módulo 5 buscava 10 de cada lado. Trocar a fórmula do BM25 pela do módulo 5 não mudou nada; trocar a profundidade das listas fez tudo bater.

Duas lições:

- **Numa refatoração, número melhor também é sinal de erro.** O objetivo era fazer igual. Uma diferença para cima esconde uma mudança de comportamento, tanto quanto uma para baixo.
- **Sem a régua, ninguém teria visto.** As duas versões rodam, respondem e parecem razoáveis. É para isso que serve o módulo 7.

Por que a profundidade importa no RRF: com listas de 10, um trecho que está em 6º numa lista e em 2º na outra soma pontos das duas e pode subir. Com listas de 4, ele nem entra na primeira.

## Quando usar LangChain, e quando não

| Use | Evite |
|---|---|
| Para trocar de provedor ou de vector store com uma linha | Quando o pipeline cabe em 50 linhas e não vai mudar |
| Quando precisa de `batch`, `stream` e async em cadeias longas | Quando cada etapa tem lógica própria (o corretivo e o grafo do módulo 6 seriam `RunnableLambda` em volta do seu código) |
| Quando quer tracing pronto (LangSmith, módulo 12) | Quando precisa saber exatamente o que vai na chamada à API |
| Para protótipos com loaders e splitters prontos | Quando a integração mora no `langchain-community` |

Na prática, o que mais rendeu aqui foi a **interface**: escrever um `BaseRetriever` ou um `BaseDocumentCompressor` é rápido, e a peça encaixa em tudo. Os componentes prontos ajudaram menos: dois deles mudavam o resultado sem avisar.

## Para revisar

Medido com modelos falsos e com a busca local. O que depende da API está marcado.

**Quanto o `batch` economiza?** Três perguntas, com um modelo falso que leva 1 s: `batch` 1,0 s, três `invoke` 3,0 s. São threads, então o ganho vem de esperar a rede. Reranker em CPU não acelera assim.

**Para que serve o `StrOutputParser`?** Sem ele, `resposta` seria um `AIMessage`, com texto, uso de tokens e metadados. O parser entrega só a string, e também no `stream`, pedaço por pedaço.

**O que vem em cada pedaço do `stream`?** Um dict com a chave que mudou:

```
{'pergunta': 'q'}
{'fontes': [Document(...)]}      as fontes chegam ANTES da resposta
{'resposta': 'O'}
{'resposta': 'i'}
```

Uma interface pode mostrar as fontes e já ir escrevendo a resposta. É o que o módulo 12 faz à mão, com eventos SSE.

**O `id_key` do `EnsembleRetriever` muda alguma pergunta?** Nestas 36, nenhuma, nem com os manuais revogados incluídos. O defeito existe (dois trechos de texto igual viram um só), mas estes documentos não têm parágrafos repetidos palavra por palavra. Continua no código porque a falha seria silenciosa quando aparecesse.

**Onde ver o prompt que chegou ao modelo?** `from langchain_core.globals import set_debug; set_debug(True)` antes do `invoke`. Cada etapa da cadeia aparece com entrada e saída. É a resposta para a maior queixa contra o framework: não saber o que ele manda.

**`json_schema` ou `function_calling`?** O primeiro usa a saída estruturada nativa, em que a API garante o formato. O segundo declara uma tool falsa e pede que o modelo a chame. (Não medido.)

### A suíte do módulo 7 na versão LangChain

O módulo 7 não precisou mudar. Ele só usa `buscador.buscar(pergunta, k).trechos`, e um adaptador de dez linhas ([avaliar_com_evals.py](experimentos/avaliar_com_evals.py)) dá essa cara ao funil do LangChain.

| | recall@4 | completo | MRR | nDCG@4 | recall@10 | contexto |
|---|---|---|---|---|---|---|
| Módulo 5, na unha | 0,62 | 0,56 | 0,55 | 0,58 | 0,65 | 890 car. |
| Módulo 8, LangChain | 0,65 | 0,59 | 0,57 | 0,59 | 0,69 | 1061 car. |

Melhorou? **Não.** As três perguntas com nota diferente receberam **os mesmos trechos, na mesma ordem**. O que muda é que aqui o título da seção faz parte do texto (`page_content`), e no módulo 6 ele fica à parte. Quando a evidência é "Prisma" e "Prisma" só está no título, uma versão marca ponto e a outra não. Quem mudou foi a régua. É a mesma lição da profundidade das listas: antes de comemorar um número, veja o que ele contou.

## Próximo passo

Módulo 9 (LangGraph): quando o fluxo tem laços e decisões, como o corretivo e o agente do módulo 6, uma cadeia em linha reta não basta.
