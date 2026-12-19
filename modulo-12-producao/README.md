# Módulo 12: Observabilidade e produção

Até aqui o RAG rodava numa CLI, uma pergunta por vez, e "funcionou" queria dizer "a resposta parecia boa". Em produção as perguntas são muitas, ao mesmo tempo, de gente que não espera. E as perguntas mudam: quanto custou hoje? Por que esta resposta demorou 20 s? O Claude caiu, e o que aconteceu com quem perguntou?

Este módulo põe o RAG do módulo 6 atrás de uma API e em volta dele o que produção pede:

- **API FastAPI com streaming** (SSE): o texto aparece enquanto é gerado;
- **fallback entre provedores**: Claude, Ollama, ou um "eco" de mentira para testar sem chave;
- **cache semântico**: pergunta igual (ou quase) não paga o modelo de novo;
- **rate limit** por cliente, com `429` e `Retry-After`;
- **métricas** (Prometheus) e **traces** (OpenTelemetry → Jaeger);
- **tudo em Docker**: `docker compose up` sobe API, Prometheus, Grafana com painel pronto e Jaeger.

## Conceito

### Métrica, trace e log: três perguntas diferentes

| | Responde | Exemplo aqui | Custo |
|---|---|---|---|
| **Métrica** | "Como está o sistema?" (números agregados no tempo) | latência p95, tokens/s, US$/hora, taxa de acerto do cache | baixo: um contador por combinação de labels |
| **Trace** | "Onde foi o tempo *desta* requisição?" | `POST /perguntar` → `rag.buscar` 17 s → `rag.gerar` 1,4 s | médio: um registro por span |
| **Log** | "O que aconteceu, em texto?" | a exceção com stack trace | varia |

Começa-se pela métrica ("o p95 subiu"), desce-se para o trace ("é a busca, não o modelo") e, se for erro, termina-se no log. Neste módulo isso aconteceu de verdade (veja "O que testar", item 5).

**Cardinalidade** é o cuidado nº 1 das métricas: cada combinação de valores de label vira uma série guardada para sempre. `rota="/perguntar"` são 2 séries. Com `rota=<url crua>`, cada scanner que testa `/wp-admin` cria uma série nova, e com `pergunta=<texto>` o Prometheus morre. Por isso o middleware em [api.py](src/producao/api.py) usa a rota **declarada**, e as perguntas só aparecem nos traces.

### Prometheus puxa, OpenTelemetry empurra

```
                     GET /metrics a cada 5 s
   Prometheus  ───────────────────────────────▶  API  (contadores na memória do processo)
       ▲
       │ PromQL
   Grafana  ──── busca traces ───▶  Jaeger  ◀──── POST /v1/traces (OTLP, em lotes) ──── API
```

A API não sabe que o Prometheus existe: só expõe `/metrics`. Já os spans saem da API ativamente (o `BatchSpanProcessor` junta e envia em segundo plano). Sem `OTEL_EXPORTER_OTLP_ENDPOINT`, os spans são criados e descartados ([rastreio.py](src/producao/rastreio.py)), e os testes usam um exportador em memória.

### Tracing para LLM: OpenTelemetry, Langfuse, LangSmith

```python
# OpenTelemetry (aqui): genérico, você escolhe os atributos
span = tracer.start_span("rag.gerar", context=ctx)
span.set_attributes({"gen_ai.provider.name": "anthropic", "gen_ai.usage.input_tokens": 474})

# Langfuse / LangSmith: feitos para LLM, guardam prompt e resposta e mostram custo por trace
@observe()                       # langfuse
def gerar(pergunta): ...

@traceable(run_type="llm")       # langsmith
def gerar(pergunta): ...
```

Os atributos `gen_ai.*` seguem a convenção semântica de GenAI do OpenTelemetry, a mesma que Langfuse e outras ferramentas entendem. O Langfuse recebe OTLP, então o mesmo código daqui pode mandar spans para ele trocando só o endpoint. A vantagem dessas ferramentas é a parte de LLM: ver o prompt inteiro, comparar versões, anotar respostas, ligar com evals (módulo 7). A desvantagem é guardar prompt e resposta, o que pode incluir dado pessoal. Aqui os spans têm tamanhos e fontes, não o texto.

### Cache de prompt × cache semântico

| | Cache de prompt (módulo 11) | Cache semântico (TODO 1) |
|---|---|---|
| Onde | no servidor da Anthropic | no seu processo |
| Chave | prefixo **idêntico**, byte a byte | pergunta **parecida** (cosseno ≥ limiar) |
| Economiza | ~95% da entrada repetida; ainda gera a resposta | a chamada inteira: 0 token, ~10 ms |
| Risco | nenhum: a resposta é gerada de novo | responder a pergunta errada |
| Validade | 5 min sem uso | a que você der (`validade`, 1 h aqui) |

O risco é real. "Qual o ramal do suporte?" e "Qual o ramal do plantão da Atlas?" são parecidas e têm respostas diferentes. Com o embedding do módulo 6, reformulações da *mesma* pergunta ficaram entre 0,73 e 0,83, e perguntas diferentes do mesmo assunto chegaram a 0,56. Não existe um limiar que separe as duas coisas sempre: 0,95 quase só pega repetição; 0,8 pega reformulação e começa a errar. Em produção, cache semântico costuma vir com escopo (por documento, por cliente) e com validade curta.

Duas regras de [servico.py](src/producao/servico.py): só se guarda resposta **inteira** (o cliente que desconecta no meio não deixa meia resposta no cache) e só resposta de verdade (o "não sei" sem trechos não entra).

### Fallback: só antes do primeiro token

```
anthropic  ──✗ 529 antes de gerar──▶  ollama  ──▶ "Segundo a fonte [1]..."        ok, ninguém percebe
anthropic  ──"Segundo a fon"──✗ caiu──▶  ollama?                                    NÃO: erro
```

Se a falha vem depois do texto começar, emendar outra resposta, de outro modelo, deixa a pessoa com meia frase de um e o resto de outro. Melhor admitir o erro. E só se tenta o próximo em **erro de provedor** (fora do ar, limite de taxa, timeout): `KeyError` é bug seu, e o fallback esconderia o bug atrás de um provedor mais lento.

O fallback daqui (entre provedores, no seu código) é diferente do `fallbacks="default"` da Anthropic (módulo 11, também usado em [provedores.py](src/producao/provedores.py)). Aquele troca de modelo **dentro** da Anthropic quando o Opus 5.5 recusa por segurança. Este troca de **empresa** quando a API inteira não responde.

### Rate limit: o balde de fichas

```
capacidade 5, 0,5 ficha/s
t=0    ●●●●●  5 perguntas seguidas: ok            (rajada)
t=0    ○○○○○  6ª: 429, Retry-After: 2
t=2    ●○○○○  1 ficha voltou
t=60   ●●●●●  cheio de novo, mas nunca mais que 5
```

Permite rajada curta e limita a média. Cada cliente (header `X-Cliente`, ou o IP) tem seu balde. Tudo na memória do processo: com 3 cópias da API, o limite real triplica. Em produção o balde fica no Redis. O `429` vem antes de qualquer trabalho: pergunta barrada não gasta embedding nem token.

### Streaming: por que SSE

```
HTTP 200, content-type: text/event-stream

event: fontes
data: {"fontes": ["ti-suporte.md, Atendimento"]}

event: texto
data: {"texto": "Segundo a fonte [1]:"}

event: fim
data: {"provedor": "eco", "modelo": "eco", "entrada": 474, "saida": 53, "cache": false}
```

É o mesmo formato que você leu da API da Anthropic no módulo 0, agora do lado de quem escreve. O ponto difícil: o `200` sai com o primeiro evento. Se o provedor cair depois, não dá mais para responder `503`: o erro vira um **evento** `erro`, e o cliente tem que tratá-lo. Por isso a rota JSON (`/perguntar`) continua existindo: ela espera a resposta inteira e pode devolver `503`.

## O que foi feito

```
src/producao/
  provedores.py       Claude, Ollama e "eco" com a mesma cara (Texto, Uso, ErroProvedor); TODO 3
  cache_semantico.py  guarda pergunta → resposta, acha a parecida; TODO 1
  limite.py           balde de fichas por cliente; TODO 2
  metricas.py         contadores e histogramas do Prometheus; TODO 4
  custo.py            US$ por modelo
  rastreio.py         OpenTelemetry → Jaeger (ou descarta, sem endpoint)
  servico.py          cache → busca → geração com fallback, soltando eventos; TODO 5 (spans)
  sse.py              eventos do serviço → Server-Sent Events; TODO 6
  api.py              FastAPI: /perguntar, /perguntar/stream, /metrics, /saude
experimentos/carga.py vários clientes ao mesmo tempo, para encher o painel
infra/                Prometheus, e o Grafana já com fontes de dados e painel
Dockerfile, docker-compose.yml
```

| TODO | Arquivo | O que fazer | Testes |
|---|---|---|---|
| 1 | [cache_semantico.py](src/producao/cache_semantico.py) | `buscar`: tira as vencidas, acha a mais parecida, só devolve acima do limiar | [test_1_cache.py](tests/test_1_cache.py) |
| 2 | [limite.py](src/producao/limite.py) | `tentar`: balde de fichas por cliente; recusa não consome | [test_2_limite.py](tests/test_2_limite.py) |
| 3 | [provedores.py](src/producao/provedores.py) | `gerar_com_fallback`: próximo provedor só antes do primeiro texto | [test_3_fallback.py](tests/test_3_fallback.py) |
| 4 | [metricas.py](src/producao/metricas.py) | `registrar_resposta`: tokens, custo e tempo até o primeiro token | [test_4_metricas.py](tests/test_4_metricas.py) |
| 5 | [servico.py](src/producao/servico.py) | spans `rag.responder` → `rag.buscar`, `rag.gerar`, com atributos, eventos e erro | [test_5_spans.py](tests/test_5_spans.py) |
| 6 | [sse.py](src/producao/sse.py) | formato SSE e erros que viram evento | [test_6_sse.py](tests/test_6_sse.py) |

Faça na ordem: os testes de API dos TODOs 2 a 6 passam por `/perguntar`, que usa o cache (TODO 1), o fallback (TODO 3) e as métricas (TODO 4). O TODO 5 é o único em que o código já funciona: ele está lá sem spans, e você os acrescenta.

Decisões:

- **A busca do módulo 6 sem autocrítica.** A autocrítica precisa da resposta inteira antes de mostrar qualquer coisa, e o streaming existe para mostrar o primeiro pedaço o quanto antes. É uma troca de qualidade por tempo até o primeiro token, e é o tipo de coisa que o módulo 7 (evals) deveria medir antes de ir para produção.
- **Provedor "eco".** Responde copiando o primeiro trecho achado, palavra por palavra. Assim a stack inteira roda sem chave e sem custo, e `eco:instavel` falha 30% das vezes, para o fallback aparecer no painel.
- **Cada `Metricas` com seu próprio registro.** O registro global do `prometheus_client` reclama de métrica duplicada quando cada teste cria uma app nova.
- **O contexto de trace passa como argumento** (`responder` → `_responder(pergunta, pai)`). O corpo do gerador só roda quando o `StreamingResponse` pede o primeiro item, em outra thread, onde o span HTTP não é mais o "atual".
- **Latência medida até o último pedaço.** Num stream, o tempo até o cabeçalho HTTP é quase zero e não diz nada.
- **Modelos de embedding num volume** (`../.cache`), não na imagem: são centenas de MB que os módulos 3 a 6 já baixaram.

## Como rodar

### Testes

```bash
cd modulo-12-producao
uv sync
uv run pytest                 # 10 passam já; os de TODO falham até você fazer
uv run pytest tests/test_1_cache.py -v
```

Nenhum teste chama API paga: os provedores são falsos e o embedding é de mentira.

### A stack (Docker)

```bash
cd modulo-12-producao
docker compose up --build -d          # API com provedores eco (sem chave)
uv run python experimentos/carga.py   # 60 s de carga
```

- Grafana: http://localhost:3000, abre direto no painel "RAG em produção"
- Prometheus: http://localhost:9090 (teste uma consulta: `rag_requisicoes_total`)
- Jaeger: http://localhost:16686, serviço `rag-producao`
- API: `curl -N -X POST localhost:8000/perguntar/stream -H 'Content-Type: application/json' -d '{"pergunta":"Qual o ramal do suporte de TI?"}'`

`/perguntar` só responde depois dos TODOs 1, 3 e 4, e `/perguntar/stream` depois do 6 também. Os traces de `rag.*` aparecem com o 5. Para comparar com outros provedores:

```bash
# Claude de verdade, com o eco como reserva (ANTHROPIC_API_KEY no ambiente)
PROVEDORES=anthropic:claude-opus-5-5,eco:eco docker compose up -d
# Ollama no compose (depois: docker compose exec ollama ollama pull llama3.2)
PROVEDORES=ollama:llama3.2,eco:eco docker compose --profile ollama up -d
# Cache mais agressivo, rate limit mais apertado
CACHE_LIMIAR=0.8 LIMITE_RAJADA=2 docker compose up -d
docker compose down                    # no fim
```

Sem Docker, a API sozinha: `PROVEDORES=eco:instavel,eco:eco uv run api` (porta 8000, sem traces).

## O que testar

1. **Fallback no painel.** Com a carga rodando, o painel "Fallbacks por provedor" mostra `eco:instavel` falhando. Abra um trace com `rag.gerar` no Jaeger e veja o evento `fallback` com o motivo. A pessoa recebeu a resposta normalmente.
2. **Desconexão.** `curl -N ... | head -c 300` corta o stream no meio. Mande a mesma pergunta de novo: não vem do cache (`"cache": false`), porque meia resposta não é guardada. No Jaeger, o trace cortado tem todos os spans fechados.
3. **Limiar do cache.** Suba com `CACHE_LIMIAR=0.8` e rode a carga de novo. A taxa de acerto sobe, porque as reformulações passam a acertar. Agora pergunte "Qual o prazo de entrega para a Farmácias Vida?" e depois "Qual o prazo de entrega do Mercados Boa Praça?". A segunda recebeu a resposta da primeira?
4. **429.** O cliente "afobado" da carga leva `429`. Tente `LIMITE_RAJADA=1` e veja os educados também sendo barrados. O `Retry-After` faz sentido com `LIMITE_POR_SEGUNDO`?
5. **Onde está o tempo.** Na verificação deste módulo, com a carga rodando, o p95 de latência passou de 20 s, com o provedor eco, que responde em ~1 s. O Jaeger mostrou o porquê: `rag.buscar` (embedding + reranker no CPU) com mediana de 17 s, contra 1,4 s de `rag.gerar`. Sozinha, a mesma busca leva ~5 s: o resto era fila, 5 clientes disputando o CPU. Repita e confira na sua máquina. O que você mudaria primeiro: tirar o reranker, limitar quantas buscas rodam ao mesmo tempo, ou cachear?
6. **Custo real.** Com `anthropic:claude-opus-5-5`, compare o painel "Ritmo de gasto" com o mesmo tráfego no `claude-haiku-5-5`. Quantas perguntas por dólar em cada um? E quanto o cache semântico economizou?
7. **Cardinalidade.** `curl localhost:8000/qualquer-coisa-$RANDOM` várias vezes e depois `curl localhost:8000/metrics | grep rag_requisicoes`. Quantas séries novas apareceram?
