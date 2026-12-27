# Módulo 4: RAG Básico

Um chat com documentos em PDF, Markdown e HTML, que responde citando a fonte. É ingênuo de propósito: serve de **baseline** para medir as melhorias dos módulos 5 e 6.

## Conceito

**RAG** (Retrieval-Augmented Generation) é dar ao modelo os trechos certos junto com a pergunta. Ele não aprende nada novo: só lê o que você buscou e responde com base nisso.

```
INDEXAR (uma vez):     arquivos -> ler -> cortar em chunks -> embedding -> pgvector
PERGUNTAR (sempre):    pergunta -> embedding -> buscar k chunks -> montar prompt -> modelo -> resposta [1]
```

Por que não mandar todos os documentos na pergunta? Com poucos, pode mandar, e costuma ser melhor. O RAG compensa quando a base não cabe no contexto, muda com frequência, ou sai caro reenviar tudo a cada pergunta.

**Chunking** é onde a maioria dos RAGs ganha ou perde:

- **Grande demais:** o embedding vira a média de vários assuntos. E o modelo de embedding tem um limite físico: o daqui lê 128 tokens (uns 600 caracteres) e **ignora o resto em silêncio**.
- **Pequeno demais:** perde o contexto. "O limite é de R$ 340" não diz limite de quê.

| | Fixo | Recursivo |
|---|---|---|
| Onde corta | A cada N caracteres, até no meio da palavra | Parágrafo, depois linha, frase, palavra |
| Sobreposição (overlap) | Importante, para salvar o que foi partido | Quase dispensável |

**Citações** deixam o usuário conferir a resposta. Mas o número entre colchetes também foi gerado pelo modelo: confira se a fonte existe.

**Quando a resposta vem errada, descubra qual metade falhou.** Se o trecho certo não foi encontrado, o problema é o retrieval, e trocar de LLM não ajuda. O `--so-busca` existe para isso.

## O que foi feito

| Arquivo | Etapa |
|---|---|
| [leitores.py](src/rag/leitores.py) | PDF, Markdown e HTML para texto |
| [chunking.py](src/rag/chunking.py) | Corte por página, fixo com sobreposição e recursivo |
| [embedder.py](src/rag/embedder.py), [armazem.py](src/rag/armazem.py) | Embedding local; gravar e buscar no pgvector |
| [geracao.py](src/rag/geracao.py) | Montar o prompt com as fontes, gerar e conferir as citações |

Por que assim:

- **Cada trecho carrega arquivo e página desde a leitura.** Se a origem se perde no caminho, não há como citar depois.
- **Indexar refaz tudo do zero, em uma transação.** Simples, e nunca mistura chunks de configurações diferentes.
- **Busca vazia não chama o modelo.** Você já sabe a resposta, não precisa pagar por ela.
- **O chat não lembra da pergunta anterior.** "E para hotel?" não funciona, porque a busca só vê essa frase. O módulo 5 resolve com query rewriting.

Os documentos são de uma empresa fictícia, a Rota Norte. Para usar os seus, aponte os comandos para outra pasta.

## Como rodar

```bash
cd modulo-04-rag-basico
uv sync
docker compose up -d --wait    # com o Docker Desktop aberto
uv run pytest
```

Sem chave:

```bash
uv run rag ler documentos                          # o texto que sai dos leitores
uv run rag indexar documentos --chunker pagina
uv run rag perguntar "quanto posso gastar com hotel?" --so-busca
```

Com credencial da Anthropic (veja o [README da raiz](../README.md#credenciais)):

```bash
uv run rag indexar documentos                      # recursivo é o padrão
uv run rag perguntar "quanto posso gastar com hotel em Recife?"
uv run rag perguntar                               # abre o chat
uv run python experimentos/2_citacoes_nativas.py "Posso levar acompanhante?"
```

Para gastar menos, use a variável `RAG_MODELO=claude-haiku-5-5`. Para desligar o banco: `docker compose down` (com `-v`, apaga os dados).

## O baseline

`uv run python experimentos/1_chunking.py` mede o retrieval em 18 perguntas com gabarito, sem chave e sem Docker. Acerto@k é a fração de perguntas em que o trecho com a resposta está entre os k primeiros.

| Chunking | Chunks | Acerto@1 | Acerto@4 | Texto enviado ao modelo |
|---|---|---|---|---|
| Página inteira | 5 | 67% | 100% | 4892 caracteres |
| Fixo 400, sem overlap | 19 | 83% | 94% | 1435 |
| Fixo 400, overlap 80 | 20 | 78% | 89% | 1532 |
| Recursivo 200 | 41 | 78% | 83% | 637 |
| **Recursivo 400 (padrão)** | 20 | 78% | 94% | 1291 |
| Recursivo 1500 | 6 | 67% | 100% | 4143 |

Leia com cuidado:

- **Os 100% enganam.** Com 5 ou 6 chunks no total, pegar 4 é pegar quase a base inteira. Em uma base grande isso não acontece.
- **Com 18 perguntas, cada uma vale quase 6 pontos.** 94% contra 89% é uma pergunta de diferença. Não dá para concluir que um chunking é melhor que o outro.

## Para revisar

A busca foi medida aqui. O que depende do modelo está marcado.

**O que se perde na leitura do PDF?** A estrutura. No HTML, "Saúde" é um `<h2>`; no PDF, "3. Hospedagem" é só uma linha igual às outras, e o texto vem quebrado no meio das frases. O corte não tem como saber que ali começa outro assunto. O módulo 5 recupera os títulos.

**Por que "A empresa ajuda a pagar creche?" falha, se a palavra está no documento?** O trecho certo fica na 13ª posição. Ele junta licença-maternidade, licença-paternidade e auxílio-creche, e o vetor é a média dos três. Uma busca por palavras acharia "creche" na hora: é o BM25 do módulo 5. Mesmo ele não resolve sozinho, e lá é o reranker que fecha essa pergunta.

**Como o recursivo 200 corta uma resposta ao meio, se ele corta entre frases?** A pergunta é o limite de hotel em São Paulo. "Em São Paulo, Rio de Janeiro e Brasília, a empresa paga até" fica num trecho e "R$ 480 por noite" no outro, porque o PDF tem quebras de linha no meio da frase, e o corte aceita a linha antes da frase. Tamanho pequeno mais texto sujo.

**Página inteira ou recursivo, na mesma pergunta?** Em "quanto posso gastar com hotel?", os dois acham em primeiro. A página tira 0,51 e entrega 1035 caracteres, metade sobre alimentação. O recursivo tira 0,64 e entrega 322, só sobre hospedagem. Trecho menor, vetor mais nítido e menos texto pago.

**"Qual a capital da França?"** A busca devolve hospedagem com 0,20: ela sempre devolve alguma coisa. Quem segura é a regra do prompt ("se não estiver nas fontes, diga que não encontrou"). (Resposta do modelo: não medida.)

**"Qual o limite para hotel em São Paulo?" e depois "e em Recife?"** Na segunda, o primeiro trecho é sobre viagens internacionais e passagens (0,26), e o de hospedagem vem em segundo, por sorte (0,24). A busca só viu "e em Recife?". O módulo 5 reescreve a pergunta antes de buscar.

**`-k` 1 ou 10?** Com 1, qualquer erro de ordem vira resposta errada: o acerto@1 é 78%, contra 94% com 4. Com 10, metade da base vai junto, você paga por ela e o modelo tem mais onde se confundir.

**`[1]` no texto ou citações nativas?** As nativas ([2_citacoes_nativas.py](experimentos/2_citacoes_nativas.py)) devolvem o trecho exato, extraído pela API, e não inventam fonte. O `[1]` funciona com qualquer provedor, e por isso `geracao.py` confere se cada número existe.

## Ideias para guardar

- **Resposta errada? Investigue nesta ordem:** o fato está no documento? Sobreviveu à leitura e ao corte? A busca trouxe (`--so-busca`)? Só então olhe o prompt e o modelo.
- **A fonte [2] existir não prova a afirmação.** Prova que o número é válido. Conferir se o texto sustenta a frase é fidelidade: Self-RAG no módulo 6, métrica no 7.
- **Documento atualizado:** apague os trechos dele e reindexe o arquivo. Aqui tudo é refeito numa transação, porque são 20 trechos. Com milhares, guarde um hash por arquivo e refaça só o que mudou.
