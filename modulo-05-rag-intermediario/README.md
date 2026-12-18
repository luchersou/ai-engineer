# Módulo 5: RAG Intermediário

O chat do módulo 4 com uma busca bem melhor, e uma medição de quanto cada melhoria vale.

## Conceito

O módulo 4 fazia uma coisa só: embedding da pergunta, k trechos mais próximos. Aqui a busca vira um funil:

```
pergunta -> [reescrita] -> busca vetorial --+
                                            +-> RRF -> 10 candidatos -> reranker -> 4 trechos -> modelo
                        -> busca BM25 ------+
            (as duas com filtro de metadados)
```

A primeira etapa é rápida e precisa só **não deixar o trecho certo de fora**. A segunda é lenta e cuida da **ordem**.

| Técnica | Problema que resolve |
|---|---|
| Chunking por estrutura | Chunk que mistura dois assuntos, ou que não diz do que trata |
| Filtro de metadados | Achar a resposta do manual revogado |
| BM25 (busca por palavras) | Códigos, siglas e nomes: "RN-5204" não tem "significado" para o embedding |
| RRF | Juntar duas listas cujas notas não são comparáveis |
| Reranking | O trecho certo veio, mas em 3º lugar |
| Query rewriting | "E em Recife?" não faz sentido sozinho |
| Multi-query | O usuário e o documento usam palavras diferentes |
| HyDE | Uma pergunta não se parece com uma resposta; então invente uma e busque por ela |

**Embedding x cross-encoder.** O embedding transforma pergunta e trecho em vetores separados, o que permite calcular os dos documentos antes. O reranker (cross-encoder) lê os dois juntos: entende muito mais, mas roda de novo para cada par. Por isso ele só vê os finalistas.

## O que foi feito

| Arquivo | Papel | Estado |
|---|---|---|
| `leitores.py` | Tudo vira Markdown com títulos, mais metadados | Pronto |
| `chunking.py` | Chunking por estrutura | **TODO 1** |
| `chunking.py` | Chunking semântico, para comparar | Pronto |
| `ranking.py` | Filtro de metadados | **TODO 2** |
| `lexica.py` | BM25 | **TODO 3** |
| `ranking.py` | RRF | **TODO 4** |
| `ranking.py` | Reranking | **TODO 5** |
| `consulta.py` | Juntar os resultados do multi-query | **TODO 6** |
| `consulta.py` | Reescrita, variações e HyDE (chamadas ao modelo) | Pronto |
| `buscador.py` | O funil, com cada peça ligável | Pronto |

Spoilers: `chunking.py` e `llm.py` contêm soluções dos TODOs do módulo 4.

Por que assim:

- **Cada melhoria é uma chave em `Config`.** Sem poder desligar uma peça, você não sabe se ela ajuda.
- **Tudo em memória, sem Docker.** São menos de 100 trechos, e o foco é a qualidade da busca. Abaixo está o equivalente no Postgres.
- **A base cresceu.** Com os 3 documentos do módulo 4, o baseline já acertava 94% e não sobrava o que melhorar. Entraram manuais de 2023, já revogados, com valores diferentes, e uma lista de códigos de erro parecidos.

No Postgres:

```sql
-- Filtro: um WHERE comum, junto da busca vetorial
SELECT texto FROM trechos WHERE vigente AND area = 'rh' ORDER BY vetor <=> $1 LIMIT 10;

-- Com índice HNSW, o filtro age DEPOIS do índice e podem voltar menos de 10 linhas.
-- O pgvector 0.8+ continua procurando se você pedir:
SET hnsw.iterative_scan = strict_order;

-- Busca por palavras nativa. O ts_rank não é BM25 (não tem idf), mas cumpre o papel
SELECT texto FROM trechos, websearch_to_tsquery('portuguese', $1) q
WHERE to_tsvector('portuguese', texto) @@ q
ORDER BY ts_rank(to_tsvector('portuguese', texto), q) DESC LIMIT 10;
```

## Como rodar

```bash
cd modulo-05-rag-intermediario
uv sync
uv run pytest                                             # vermelho = TODO
uv run rag "o que é RN-5204?" --so-busca --baseline       # já funciona: a busca do módulo 4
uv run python experimentos/comparar.py                    # mostra o baseline e os TODOs que faltam
```

Depois dos TODOs 1 a 5:

```bash
uv run rag "o que é RN-5204?" --so-busca                  # sem chave
uv run rag "diária de hotel" --so-busca --antigos         # inclui os revogados
uv run rag "posso levar minha esposa na viagem?"          # com credencial da Anthropic
uv run rag                                                # chat, agora com memória da conversa
uv run rag "quanto gasto com hotel?" --consulta multi     # ou hyde (TODO 6)
```

Na primeira vez, o reranker multilíngue baixa cerca de 560 MB para `.cache/`, na raiz. O experimento baixa também o modelo só em inglês, de 80 MB.

## Resultados

`experimentos/comparar.py`, com uma solução dos TODOs: 36 perguntas, melhorias somadas uma por vez.

| Configuração | Acerto@1 | Acerto@4 | Versão | Literal | Paráfrase | Tempo |
|---|---|---|---|---|---|---|
| Baseline (módulo 4) | 56% | 83% | 50% | 38% | 67% | 12 ms |
| *Chunking semântico no lugar do recursivo* | 44% | 75% | 30% | 38% | 56% | 11 ms |
| + estrutura | 47% | 92% | 30% | 25% | 67% | 12 ms |
| + filtro de vigência | 64% | 92% | 90% | 25% | 67% | 11 ms |
| + híbrida (BM25 + RRF) | 61% | 94% | 90% | 50% | 50% | 11 ms |
| + rerank só em inglês | 67% | 92% | 70% | 100% | 50% | 425 ms |
| **+ rerank multilíngue** | **100%** | **100%** | 100% | 100% | 100% | 2368 ms |
| *O mesmo, sem a híbrida* | 97% | 97% | 90% | 100% | 100% | 2380 ms |

Versão, literal e paráfrase mostram o acerto@1 por tipo de pergunta.

O que dá para tirar daqui:

- **Uma melhoria pode piorar o número sozinha e ajudar no conjunto.** Estrutura e híbrida baixaram o acerto@1, mas subiram o acerto@4. Elas trazem o trecho certo para o funil; o reranker põe em primeiro.
- **O modelo certo importa mais que a técnica.** O reranker em inglês, comum em tutoriais, deixou as paráfrases em 50%. O multilíngue foi a 100%.
- **A opção mais sofisticada nem sempre ganha.** O chunking semântico perdeu do corte simples. Estes documentos têm títulos, e título é melhor pista de assunto que embedding.
- **Qualidade custou tempo:** de 12 ms para mais de 2 s por pergunta, em CPU. Com GPU ou um reranker por API, como o Cohere Rerank, cai bastante.

**Desconfie dos 100%.** São 36 perguntas, uma vale quase 3 pontos, e quem escreveu as perguntas também escreveu os documentos. Os 100% dizem que este teste ficou fácil para esta busca, não que ela nunca erra. Multi-query e HyDE não foram medidos, porque usam a API: rode com `--llm`.

## O que testar

1. Rode `comparar.py --erros`. Que tipo de pergunta cada técnica conserta? Alguma passou a errar o que acertava?
2. Depois do TODO 3, veja por que a híbrida piora as paráfrases. Que palavra comum puxa o trecho errado?
3. Busque "RN-5204" com e sem `--baseline`.
4. Busque "diária de hotel" com `--antigos`. Por que o manual revogado vem em primeiro, até com o reranker? O que só o metadado sabe?
5. Mude `candidatos` de 10 para 4 e para 20. O que acontece com acerto e tempo?
6. Escreva 5 perguntas que façam o pipeline completo errar. É assim que um teste melhora.
7. No chat: "qual o limite para hotel em São Paulo?" e depois "e em Recife?". Compare com o módulo 4.
8. Rode `comparar.py --llm`. Multi-query e HyDE ganham da híbrida pura? Pagam a chamada extra?

## Perguntas para fechar

- Se você só pudesse adicionar **uma** técnica ao módulo 4, qual seria? E se a resposta precisasse sair em 200 ms?
- Por que o filtro precisa agir antes de escolher os k?
- O reranker recebe 10 candidatos, e o trecho certo ficou em 11º. O que fazer?
