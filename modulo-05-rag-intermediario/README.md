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

| Arquivo | Papel |
|---|---|
| [leitores.py](src/rag/leitores.py) | Tudo vira Markdown com títulos, mais metadados |
| [chunking.py](src/rag/chunking.py) | Chunking por estrutura e semântico, para comparar |
| [lexica.py](src/rag/lexica.py) | BM25 |
| [ranking.py](src/rag/ranking.py) | Filtro de metadados, RRF e reranking |
| [consulta.py](src/rag/consulta.py) | Reescrita, variações, HyDE e a junção dos resultados |
| [buscador.py](src/rag/buscador.py) | O funil, com cada peça ligável |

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
uv run pytest
uv run python experimentos/comparar.py                    # sem chave; alguns minutos em CPU
uv run rag "o que é RN-5204?" --so-busca --baseline       # a busca do módulo 4
uv run rag "o que é RN-5204?" --so-busca                  # sem chave
uv run rag "diária de hotel" --so-busca --antigos         # inclui os revogados
uv run rag "posso levar minha esposa na viagem?"          # com credencial da Anthropic
uv run rag                                                # chat, agora com memória da conversa
uv run rag "quanto gasto com hotel?" --consulta multi     # ou hyde
```

Na primeira vez, o reranker multilíngue baixa cerca de 560 MB para `.cache/`, na raiz. O experimento baixa também o modelo só em inglês, de 80 MB.

## Resultados

`experimentos/comparar.py`: 36 perguntas, melhorias somadas uma por vez.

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

## Para revisar

Tudo medido aqui, menos o que usa a API.

**O que cada técnica conserta, e o que ela estraga?** (`comparar.py --erros`)

| Técnica | Consertou | Passou a errar |
|---|---|---|
| Filtro de vigência | as perguntas em que o manual de 2023 respondia | |
| Híbrida | códigos (RN-5204, RN-5201) e ramais, que subiram para 2º | "Cerveja no jantar" (4º), "receber dinheiro antes de viajar" (2º), "computador novo" (2º), "de quantos em quantos dias trocar a senha" (fora) |
| Rerank só em inglês | todos os literais | paráfrases em português |
| Rerank multilíngue | tudo o que faltava | |

**Por que a híbrida piora as paráfrases?** Porque o BM25 vê palavras, não a pergunta. Em "De quantos em quantos dias preciso **trocar** a **senha**?", os primeiros dele são "conta bloqueada por excesso de tentativas de *senha*" e "pode *trocar* por auxílio-combustível". Em "receber **dinheiro** antes de viajar", o primeiro é "20 minutos para *receber* a mercadoria". Uma palavra comum basta para um trecho errado ganhar pontos no RRF.

**"RN-5204", com e sem a híbrida?** No baseline, os códigos do grupo certo vêm em 3º. No funil completo, em 1º. Para o embedding, todos os códigos são quase o mesmo texto.

**Por que o manual revogado ganha até com o reranker?** Com `--antigos`, "diária de hotel" dá 3,76 ao de 2023 e 2,84 ao atual. Ele está certo pelo que lê: o texto antigo responde de forma mais direta. Que ele foi revogado não está no texto, só no metadado. Nenhum modelo melhor resolve isso.

**`candidatos` em 4, 10 ou 20?**

| Candidatos | Acerto@1 | Tempo por pergunta |
|---|---|---|
| 4 | 100% | 0,9 s |
| 10 (padrão) | 100% | 2,4 s |
| 20 | 100% | 5,3 s |

O tempo cresce junto com o número de pares que o reranker lê, e o acerto não muda. Nesta base, 4 bastariam. O 10 é folga para perguntas mais difíceis que estas 36, e essa folga custa 1,5 s: numa base real, é a primeira coisa a medir.

**Que perguntas ainda quebram este funil?** Estas quatro, escritas para isso:

| Pergunta | O que acontece | Precisa de |
|---|---|---|
| "Quanto gasto no total com hotel e comida em 3 dias em Recife?" | acha os dois trechos, com notas baixas (-4,3 e -4,9); a conta fica para o modelo | ferramenta de cálculo (módulo 2) |
| "O que mudou no limite de hotel do manual antigo para o atual?" | só vê o atual: o filtro esconde o antigo | buscar sem filtro, de propósito |
| "Quais despesas de viagem não são reembolsadas?" | a lista está espalhada, e só 4 trechos entram | seção inteira ou várias buscas (módulo 6) |
| "Posso trabalhar de casa na sexta?" | a resposta não existe, e vem "atendimento de segunda a sexta" com -5,9 | saber desistir (corretivo, módulo 6) |

**"E em Recife?" ficou melhor que no módulo 4?** Aqui, buscar isso cru já traz hospedagem em 1º, mas por acaso: o 2º é vale-refeição e o 3º, acidentes. Reescrita como "Qual o limite para hotel em Recife?", os quatro são de hospedagem e alimentação. A reescrita usa a API; a busca pela pergunta já reescrita foi medida.

**Multi-query e HyDE valem a chamada extra?** Não medido (`--llm`). Com 100% nestas perguntas, não há o que ganhar: seria preciso um conjunto mais difícil.

## Ideias para guardar

- **Uma técnica só para somar ao módulo 4?** O reranker multilíngue, com o filtro de vigência se houver documento revogado. Sem a híbrida, os dois já chegam a 97%. Se a resposta precisa sair em 200 ms, o reranker em CPU está fora: ficam filtro e híbrida, com 94% de acerto@4, e o modelo lê os quatro.
- **O filtro age antes de escolher os k.** Depois, ele tiraria trechos da lista pronta: se 3 dos 4 fossem do manual antigo, sobraria um.
- **O trecho certo ficou em 11º, e o reranker recebe 10.** Ele não conserta o que não vê. Aumente `candidatos` (e pague em tempo), ou melhore a primeira etapa, que só precisa não deixar o certo de fora.
