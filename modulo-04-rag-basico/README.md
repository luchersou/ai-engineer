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

| Arquivo | Etapa | Estado |
|---|---|---|
| `leitores.py` | PDF, Markdown e HTML para texto | Pronto |
| `chunking.py` | Corte fixo, com sobreposição | **TODO 1** |
| `chunking.py` | Corte recursivo | **TODO 2** |
| `embedder.py`, `armazem.py` | Embedding local, gravar e buscar no pgvector | Pronto (contém uma solução do TODO 4 do módulo 3) |
| `geracao.py` | Montar o prompt com as fontes | **TODO 3** |
| `geracao.py` | Conferir as citações | **TODO 4** |
| `geracao.py` | Juntar tudo | **TODO 5** |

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
uv run pytest                  # vermelho = TODO
```

Já funciona, sem chave e antes dos TODOs:

```bash
uv run rag ler documentos                          # o texto que sai dos leitores
uv run rag indexar documentos --chunker pagina
uv run rag perguntar "quanto posso gastar com hotel?" --so-busca
```

Depois dos TODOs, com credencial da Anthropic (veja o [README da raiz](../README.md#credenciais)):

```bash
uv run rag indexar documentos                      # recursivo é o padrão
uv run rag perguntar "quanto posso gastar com hotel em Recife?"
uv run rag perguntar                               # abre o chat
uv run python experimentos/2_citacoes_nativas.py "Posso levar acompanhante?"
```

Para gastar menos, use a variável `RAG_MODELO=claude-haiku-5-5`. Para desligar o banco: `docker compose down` (com `-v`, apaga os dados).

## O baseline

`uv run python experimentos/1_chunking.py` mede o retrieval em 18 perguntas com gabarito, sem chave e sem Docker. Acerto@k é a fração de perguntas em que o trecho com a resposta está entre os k primeiros. Com uma solução dos TODOs, deu:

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

## O que testar

1. Rode `rag ler documentos` e compare o PDF com o HTML. O que se perdeu no PDF? Os títulos ainda parecem títulos?
2. Rode o experimento 1 com `--erros`. Por que "A empresa ajuda a pagar creche?" falha, se a palavra "creche" está no documento? Que tipo de busca acharia?
3. No recursivo 200, uma resposta aparece como "cortada ao meio". Como isso acontece, se o corte é entre frases?
4. Indexe com `--chunker pagina` e depois com o padrão, e compare o `--so-busca` da mesma pergunta.
5. Pergunte algo fora dos documentos, como "qual a capital da França?". O modelo respeita a regra de só usar as fontes?
6. No chat, pergunte "qual o limite para hotel em São Paulo?" e depois "e em Recife?". O que a busca encontra na segunda?
7. Mude `-k` para 1 e para 10. O que acontece com a resposta e com os tokens?
8. Compare suas citações `[1]` com as nativas do experimento 2. Qual mostra o texto exato? Qual funcionaria com outro provedor?

## Perguntas para fechar

- Uma resposta veio errada. Em que ordem você investiga?
- O modelo citou [2], e a fonte 2 existe. Isso prova que a afirmação está certa?
- Um documento foi atualizado. O que precisa ser refeito no índice?
