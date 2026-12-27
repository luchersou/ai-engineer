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

| Arquivo | O que faz |
|---|---|
| [tipos.py](src/comparador/tipos.py) | A `Resposta` que todo provedor devolve |
| [provedores/](src/comparador/provedores/) | Uma chamada com streaming por API: Anthropic, OpenAI, Gemini e Ollama |
| [custo.py](src/comparador/custo.py) | Tokens × preço, por modelo |
| [sampling.py](src/comparador/sampling.py) | Softmax com `temperature` e corte `top_p`, para ver o sorteio sem API |
| [cli.py](src/comparador/cli.py) | Roda os provedores e monta a tabela |

Comece a revisão por `anthropic_api.py` e leia os outros três ao lado dele: a estrutura é a mesma, só mudam os nomes dos eventos e dos campos.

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
uv run pytest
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

## Para revisar

Os números de tokens e de sampling foram medidos aqui. O que depende de uma API paga está marcado como não medido.

**A mesma frase gasta os mesmos tokens em português e em inglês?** Quase, com um tokenizador atual (`o200k`). "The cat sat on the mat." dá 7 tokens, e "O gato sentou no tapete." dá 8. "How are you today?" e "Como você está hoje?" dão 5 cada. Nome comum é barato ("Lucas" é 1 token); palavra rara é quebrada em pedaços ("inconstitucionalissimamente" são 5). "strawberry" vira 3 pedaços, e por isso contar letras é difícil para um LLM: ele não vê as letras.

**Com que temperatura "banana" vira uma opção real?** Na simulação, "banana" tem 0% até T=0,5, 0,1% em T=1 e 2% em T=2. Subir a temperatura dá chance às opções ruins, não só às criativas. O `top_p=0.9` a elimina: em T=1 sobram azul, nublado e limpo; em T=2 entra também "escuro". O corte vem antes do sorteio, e é por isso que ele segura uma temperatura alta.

**Uma medição basta para dizer quem é mais rápido?** Não. A latência depende da fila do provedor, da rede e do tamanho da resposta. Compare medianas de várias chamadas, e o TTFT separado do total. (Não medido.)

**"Responda só: ok". Por que pode haver muito mais tokens de saída que o texto?** Porque o raciocínio conta como saída, mesmo invisível. No Gemini ele vem em campo separado, e `gemini_api.py` soma os dois para o custo sair certo.

**O que acontece com `MAX_TOKENS = 50`?** A resposta é cortada, e a coluna `parada` mostra o motivo com o nome de cada API (`max_tokens`, `max_output_tokens`...). Se o modelo raciocina primeiro, o teto pode acabar antes do primeiro texto: resposta vazia, e paga. (Não medido.)

**Em qual evento do SSE chega a contagem final de tokens?** No `message_delta`, perto do fim. O `message_start` só traz a entrada. Quem corta a conexão antes do fim não sabe quanto gastou.

**Quando o modelo caro compensa?** Quando o barato erra. Não dá para responder com uma pergunta só: é preciso um conjunto de perguntas e uma régua, que é o módulo 7.

## Ideias para guardar

- **Uma conversa longa fica mais cara a cada mensagem** porque o histórico inteiro é reenviado. Dez turnos de 500 tokens não custam 5 mil de entrada: custam a soma 500 + 1000 + 1500..., mais de 27 mil. O módulo 11 trata disso com resumo e cache.
- **"Cabe na context window" não quer dizer "é boa ideia mandar tudo".** Você paga por tudo, espera mais, e o que importa disputa atenção com o que não importa.
- **Streaming resolve a lentidão percebida**, quando a resposta é longa e uma pessoa está lendo. Não resolve quando o TTFT é alto (raciocínio longo, fila) nem quando quem consome é um programa que precisa do JSON inteiro.
