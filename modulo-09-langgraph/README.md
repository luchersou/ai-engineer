# Módulo 9: LangGraph

Um agente de pesquisa para os funcionários da Rota Norte. Ele busca nos documentos do módulo 6, liga as informações (código de erro → sistema → equipe → pessoa) e, quando é preciso agir (abrir um chamado, mandar uma mensagem), **para e pede aprovação** antes.

O módulo 8 montava cadeias em linha reta. Um agente não é uma linha: ele decide, volta, repete e às vezes precisa esperar uma pessoa. É para isso que existe o LangGraph.

## Conceito

### Grafo de estado

| Peça | O que é | Aqui |
|---|---|---|
| **Estado** | Um `TypedDict` que passa de nó em nó | `EstadoAgente`: só `messages` |
| **Reducer** | Como juntar o que o nó devolve com o que já existia | `add_messages`: acrescenta, e **substitui** quando o id é igual |
| **Nó** | Função que recebe o estado e devolve **só o que mudou** | `modelo`, `ferramentas`, `aprovar` |
| **Aresta** | Caminho fixo | `ferramentas → modelo` |
| **Aresta condicional** | Função que lê o estado e escolhe o próximo nó | `rotear` (TODO 1) |
| **Command** | O nó muda o estado **e** escolhe o próximo, numa resposta só | `aprovar`, `supervisor` |

### O agente

É o loop do módulo 2, desenhado como grafo:

```
START -> modelo --(sem tool)--------------------------> END
           ^   \--(só pesquisa)--> ferramentas --+
           |    \--(alguma ação)--> aprovar ------+  (aprova, edita ou rejeita)
           +-------------------------------------+
```

No módulo 2, o loop era um `while` com `if`s. Aqui, cada `if` virou uma aresta, e isso traz três coisas que o `while` não tinha:

- **Checkpoint a cada passo.** O estado é gravado depois de cada nó. Dá para parar, fechar o programa e continuar depois.
- **Pausa no meio.** `interrupt()` congela o grafo esperando uma pessoa, sem prender nenhuma thread.
- **Histórico.** Cada checkpoint fica guardado: dá para ver o que aconteceu passo a passo (`--historico`) e voltar a qualquer um.

### Aprovação humana (`interrupt`)

```python
decisao = interrupt({"tool": "abrir_chamado", "args": {...}})   # para aqui
...
grafo.invoke(Command(resume={"decisao": "aprovar"}), config)   # continua daqui
```

O detalhe que mais confunde: **no resume, o nó roda de novo desde o começo**. Cada `interrupt` devolve o valor do resume, na ordem em que aparecem. Por isso, nada antes de um `interrupt` pode ter efeito colateral. Se você gravar no banco e depois chamar `interrupt`, grava duas vezes.

Só as tools da lista `SENSIVEIS` ([ferramentas.py](src/agente_pesquisa/ferramentas.py)) passam pela aprovação. Esquecer uma tool nessa lista é o bug mais caro do módulo: a ação roda sem ninguém ver, e nenhum teste falha.

### Memória persistente (checkpointer)

```python
with SqliteSaver.from_conn_string("estado/conversas.sqlite") as cp:
    grafo = montar_agente(..., checkpointer=cp)
    grafo.invoke(entrada, {"configurable": {"thread_id": "ana"}})
```

O `thread_id` é a conversa. Mesma thread: o agente lembra de tudo. Thread nova: começa do zero. A CLI usa SQLite, então a conversa sobrevive a fechar o terminal, inclusive no meio de uma aprovação.

Isso é memória de **uma conversa**. Lembrar da pessoa entre conversas diferentes é assunto do módulo 11.

### Multi-agente: supervisor

```
START -> supervisor --> pesquisador (subgrafo: só buscar_documentos)  --+
            ^      \--> executor    (subgrafo: só ações, com aprovação) --+
            |       \--> END                                             |
            +------------------------------------------------------------+
```

Os dois especialistas são o **mesmo** `montar_agente`, com tools e system diferentes, usados como nós do grafo pai. Isso é o "hierárquico": grafos dentro de grafos. O `interrupt` do executor sobe até quem chamou o supervisor, e o `resume` desce de volta.

| | Agente único | Supervisor |
|---|---|---|
| Chamadas ao modelo | menos | mais: o supervisor decide a cada rodada |
| Quem pode agir | o mesmo modelo que lê os documentos | só o executor, que nunca vê a busca |
| Prompt | um, com todas as regras | um por papel, mais curto |
| Erro típico | age antes de pesquisar | roteia para o especialista errado, ou fica em ciclo |
| Limite | `recursion_limit` (passos do grafo) | `MAX_RODADAS` e `recursion_limit` |

Comece pelo agente único. O supervisor compensa quando as tools são muitas, ou quando quem age precisa ficar separado de quem lê conteúdo externo (o módulo 13 volta nisso: um documento com prompt injection não consegue mandar o pesquisador agir).

### Lado a lado: o seu grafo e o pronto

O TODO 3 monta o grafo à mão. O LangChain 1.x tem o mesmo agente pronto:

```python
agente = create_agent(
    llm, ferramentas, system_prompt=SYSTEM_AGENTE, checkpointer=InMemorySaver(),
    middleware=[HumanInTheLoopMiddleware(interrupt_on={"abrir_chamado": True, "enviar_mensagem": True})],
)
```

`tests/test_0_pronto.py` mostra que ele também para antes de agir, e [experimentos/pronto.py](experimentos/pronto.py) roda os dois lado a lado. As diferenças que importam:

| | O seu (`aprovar`) | `HumanInTheLoopMiddleware` |
|---|---|---|
| Várias ações na mesma resposta | um `interrupt` por ação | um `interrupt` com todas, uma decisão por ação |
| Ao **editar** | reescreve a chamada no histórico (mesmo id) | mantém a chamada original e avisa o modelo que uma pessoa trocou |
| Quando ajustar | é seu, mude o que quiser | é um middleware: configura, não reescreve |

A diferença na edição é uma escolha de projeto. Reescrever é mais simples, mas o modelo passa a "lembrar" de algo que não pediu. Manter o original preserva o que aconteceu, ao custo de uma mensagem a mais. Não existe resposta certa: decida e saiba por quê.

## O que foi feito

Prontos: tools (busca do módulo 6 e um sistema de chamados falso, em JSONL), nós `modelo` e `ferramentas`, decisor do supervisor, montagem, CLI e experimento. Ficaram 5 TODOs:

| # | Arquivo | O que fazer |
|---|---|---|
| 1 | [agente.py](src/agente_pesquisa/agente.py) | `rotear`: a aresta condicional |
| 2 | [agente.py](src/agente_pesquisa/agente.py) | `aprovar`: `interrupt` e as três decisões |
| 3 | [agente.py](src/agente_pesquisa/agente.py) | `montar_agente`: nós, arestas e `compile` |
| 4 | [supervisor.py](src/agente_pesquisa/supervisor.py) | `supervisionar`: decidir e mandar com `Command` |
| 5 | [supervisor.py](src/agente_pesquisa/supervisor.py) | `montar_supervisor`: subgrafos como nós |

Por que o nó `ferramentas` não é o `ToolNode` pronto: o `ToolNode` executa todos os pedidos da mensagem, inclusive o que a pessoa rejeitou.

## Como rodar

```bash
uv sync
uv run pytest                     # ou tests/test_1_rotear.py, um TODO por vez
```

Os testes usam um modelo falso que segue um roteiro: o grafo inteiro roda, com interrupts, resume e SQLite, sem chave.

Com chave (`ant auth login` ou `ANTHROPIC_API_KEY`):

```bash
uv run agente "RN-6305 travou meu pedido. Abra um chamado para a equipe certa."
uv run agente "Quem atende a Autopeças Sul e em quantos dias ela paga?"
uv run agente "E o contrato dela, qual a multa?"          # mesma thread: lembra da conversa
uv run agente "Mande para a Helena o resumo do RN-5204" --thread outra
uv run agente "RN-6305 travou, abra um chamado" --modo supervisor

uv run agente --historico                  # checkpoints da thread "padrao"
uv run agente --acoes                      # o que já foi "executado" no sistema falso
uv run python experimentos/pronto.py "RN-6305 travou meu pedido. Abra um chamado para a equipe certa."
```

A busca é a do módulo 5 (config `MODULO_5` do módulo 6), que roda localmente: na primeira vez o reranker carrega por alguns segundos. Conversas e ações ficam em `estado/`, fora do git. Apague a pasta para começar do zero.

O modelo padrão é o `claude-opus-5-5`. Para gastar menos: `RAG_MODELO=claude-haiku-5-5`.

## O que testar

1. Peça uma ação e feche o terminal (Ctrl+C) na hora da aprovação. Rode `uv run agente` de novo, sem pergunta. De onde ele continuou? Veja o `--historico`.
2. Na aprovação, **rejeite** com um motivo ("a equipe é a Atlas"). O que o agente faz com o motivo?
3. Peça "abra um chamado para o RN-6305" com `--modo agente` e com `--modo supervisor`. Quantas chamadas ao modelo cada um fez? Quem pesquisou antes de agir?
4. Em `ferramentas.py`, tire `enviar_mensagem` de `SENSIVEIS` e peça para mandar uma mensagem. Algum teste falhou? (Depois, volte.)
5. Ponha um `print("gravando")` no começo de `aprovar`, antes do `interrupt`. Aprove uma ação. Quantas vezes imprimiu? Por quê?
6. `uv run agente --historico`, escolha um checkpoint e, no REPL, rode `grafo.invoke(None, {"configurable": {"thread_id": "padrao", "checkpoint_id": "..."}})`. O que acontece? (Isso é "voltar no tempo".)
7. Rode `experimentos/pronto.py` com a mesma pergunta do item 3. O comportamento é igual ao do seu grafo? Onde o código ficou mais curto, e o que você deixou de controlar?
8. Desafio: dê ao pesquisador um jeito de pesquisar várias perguntas **em paralelo** com `Send` (map-reduce). Em que pergunta isso ajudaria?

## Próximo passo

Módulo 10 (MCP): expor a busca como um servidor MCP, para que este agente, o Claude Code ou o Claude Desktop usem a mesma ferramenta.
