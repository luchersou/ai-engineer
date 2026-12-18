# Módulo 0: Fundamentos de LLM

Uma CLI que faz a mesma pergunta a vários provedores e compara latência, tokens e custo, chamando cada API direto, sem framework.

## Conceito

**Token** é a unidade que o modelo lê, escreve e cobra. Não é palavra nem letra: é um pedaço de texto de um vocabulário fixo. Cada fornecedor tem o seu, então o mesmo texto dá contagens diferentes em cada um.

**Context window** é o máximo de tokens por chamada, contando entrada e saída. As chamadas deste módulo não têm memória: numa conversa você reenvia o histórico inteiro, e paga por ele, a cada turno.

**Custo** = tokens de entrada × preço de entrada + tokens de saída × preço de saída. Na tabela deste módulo a saída custa de 5 a 8 vezes mais. O raciocínio (thinking) conta como saída, mesmo quando você não o vê.

**Streaming** não deixa a resposta mais rápida, deixa a *espera* menor. Por isso medimos dois tempos: TTFT (até o primeiro texto) e total.

**Sampling** é o sorteio do próximo token:

| Parâmetro | O que faz |
|---|---|
| `temperature` | Muda o contraste entre as probabilidades |
| `top_p` | Corta os tokens improváveis antes do sorteio |
| `max_tokens` | Teto de saída. Corta no meio, não pede para resumir |
| `stop` | Para quando o modelo gera um texto que você escolheu |

> **Cuidado com tutoriais antigos.** Nos modelos atuais da nuvem, `temperature` e `top_p` quase não existem mais: o SDK da Anthropic usado aqui não tem esses parâmetros, o Gemini 4 ignora os valores e o `gpt-6-luna` só os aceita com `reasoning.effort` em `none`. Para controlar o resultado hoje, use o prompt e o nível de esforço. O conceito continua valendo para modelos locais, e é por isso que o experimento 2 usa uma simulação e o Ollama.

## O que foi feito

| Arquivo | Estado |
|---|---|
| `tipos.py`, `cli.py` | Pronto |
| `provedores/anthropic_api.py` | Pronto, é a sua referência |
| `custo.py` | **TODO 1** |
| `provedores/openai_api.py` | **TODO 2** |
| `provedores/gemini_api.py` | **TODO 3** |
| `provedores/ollama_local.py` | **TODO 4** |
| `sampling.py` | **TODO 5** (`top_p`) |

Por que assim:

- **Todo provedor devolve a mesma `Resposta`.** Só a camada `provedores/` conhece as diferenças entre as APIs. Trocar de fornecedor não mexe no resto.
- **O cliente entra como argumento de `gerar()`.** É o que permite testar com um cliente falso, sem rede.
- **As chamadas rodam uma de cada vez.** Em paralelo, os textos se misturariam na tela.

As três APIs lado a lado:

| | Anthropic | OpenAI | Gemini |
|---|---|---|---|
| Entrada | `messages=[...]` | `input=` | `input=` |
| Teto | `max_tokens` (obrigatório) | `max_output_tokens` | `generation_config` |
| Pedaço de texto | `stream.text_stream` | `response.output_text.delta` | `step.delta` |
| Raciocínio nos tokens | dentro da saída | dentro da saída | em campo separado |

## Como rodar

```bash
cd modulo-00-fundamentos
uv sync
uv run pytest                                # vermelho = TODO
uv run python experimentos/1_tokens.py       # sem chave
uv run python experimentos/2_sampling.py     # sem chave
```

Com credenciais (veja o [README da raiz](../README.md#credenciais)):

```bash
uv run comparador "O que é um token?" --provedores anthropic
uv run --env-file ../.env comparador "O que é um token?"
uv run --env-file ../.env comparador "O que é um token?" --nivel pequeno
uv run python experimentos/3_sse_cru.py
```

Para o Ollama, instale por [ollama.com](https://ollama.com), rode `ollama pull llama3.2` e use `--provedores ollama`.

Os modelos do nível `padrao` custam de 3 a 40 vezes mais por token que os do `pequeno`, dependendo do provedor. O Gemini tem camada gratuita nos dois modelos usados aqui.

## O que testar

1. `1_tokens.py`: a mesma frase em português e em inglês gasta os mesmos tokens? E o seu nome?
2. `2_sampling.py`: com que temperatura "banana" começa a ter chance real? O que o `top_p` faz com ela?
3. Rode a mesma pergunta três vezes. Quanto a latência varia? Uma medição só basta para dizer quem é mais rápido?
4. Peça "responda só: ok". Por que pode haver muito mais tokens de saída do que o texto visível?
5. Baixe `MAX_TOKENS` para 50. O que aparece na coluna `parada` de cada provedor? Veio algum texto?
6. `3_sse_cru.py`: em qual evento chega a contagem final de tokens?
7. Compare os níveis `padrao` e `pequeno` numa pergunta fácil e numa difícil. Quando o caro compensa?

## Perguntas para fechar

- Por que uma conversa longa fica mais cara a cada mensagem?
- Por que "cabe na context window" não significa "é boa ideia mandar tudo"?
- Se o usuário reclama de lentidão, quando streaming resolve e quando não resolve?
