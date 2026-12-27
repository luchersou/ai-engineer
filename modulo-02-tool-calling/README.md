# Módulo 2: Tool Calling

Um agente "na unha", sem framework, com três tools: calculadora, busca em documentos internos e clima falso.

## Conceito

**O modelo não executa nada.** Ele só devolve um pedido: "quero chamar `clima` com `cidade=Recife`". Quem executa é o seu código, que manda o resultado de volta. O agente é esse vai e vem dentro de um loop:

```
pergunta -> modelo -> stop_reason?
              ^          |-- end_turn:  responde e acaba
              |          |-- tool_use:  seu codigo executa
              |                              |
              +------- tool_result <---------+
```

**Como o modelo decide chamar uma tool?** Pela pergunta, pelo system prompt e pela definição da tool: nome, descrição e schema. Ele nunca vê o código. Por isso a descrição é prompt: diga o que a tool faz, quando usar e o que ela não faz.

**No seu loop, a API não guarda a conversa.** Cada passo reenvia tudo: pergunta, pedidos e resultados. Por isso os tokens de entrada crescem a cada passo.

**Erro é informação.** Se a tool falha, o erro volta como `tool_result` com `is_error: true`. O modelo pode corrigir o argumento, tentar outro caminho ou avisar o usuário.

**Tools paralelas:** o modelo pode pedir várias de uma vez. Execute ao mesmo tempo e devolva todos os resultados em **uma** mensagem. Separar em várias mensagens ensina o modelo a parar de pedir em paralelo.

## O que foi feito

| Arquivo | Papel |
|---|---|
| [ferramentas.py](src/agente/ferramentas.py) | Calculadora, clima e busca: a função e a definição que o modelo lê |
| [execucao.py](src/agente/execucao.py) | Executa um pedido, transforma erro em texto e roda vários em paralelo |
| [loop.py](src/agente/loop.py) | O loop do agente |
| [cli.py](src/agente/cli.py) | CLI e modo `--um-passo` |
| [experimentos/com_tool_runner.py](experimentos/com_tool_runner.py) | O mesmo com o loop do SDK |

Leia nesta ordem: `ferramentas.py`, `execucao.py`, `loop.py`.

Por que assim:

- **A calculadora não usa `eval()`.** O argumento vem do modelo, que pode ter sido influenciado por um texto malicioso. Trate como entrada de um desconhecido.
- **O loop tem limite de passos.** Sem ele, um agente confuso gasta dinheiro para sempre.
- **`strict: true` nas tools.** Garante o *formato* dos argumentos, como no módulo 1. O valor ainda pode estar errado, então a tool valida.
- **O loop recebe as tools como argumento.** Permite testar com tools falsas e, depois, dar a cada agente só o que ele precisa.

## Como rodar

```bash
cd modulo-02-tool-calling
uv sync
uv run pytest
```

Com credencial da Anthropic (veja o [README da raiz](../README.md#credenciais)):

```bash
uv run agente "Como está o tempo em Recife?" --um-passo    # só o pedido, sem executar
uv run agente "Como está o tempo em Recife e em Curitiba?"
uv run agente "Passei 4 dias viajando. Quanto posso gastar com comida no total?"
uv run python experimentos/com_tool_runner.py "Quanto é 17% de 2340?"
```

Para gastar menos, use a variável `AGENTE_MODELO=claude-haiku-5-5`.

## Para revisar

O comportamento do modelo **não foi medido** (precisa de chave). O do código está nos testes.

**`--um-passo`: o clima foi consultado?** Não. O `stop_reason` é `tool_use` e a resposta só traz o pedido, com nome e argumentos. Quem consulta é o seu código, no passo seguinte.

**A pergunta da viagem cabe em um passo?** Não: a conta (4 × o limite diário) depende do número que a busca vai trazer. São três chamadas: pedir a busca, pedir a conta, responder. Só pedidos **independentes** vão juntos.

**Quanto o paralelo economiza?** Com três cidades, o tempo passa a ser o da consulta mais lenta, e não a soma. O [test_4_paralelo.py](tests/test_4_paralelo.py) prova com uma barreira: três threads precisam estar dentro ao mesmo tempo. Os resultados voltam na ordem dos pedidos e em uma mensagem só.

**Manaus não existe na base. E aí?** O erro volta como `tool_result` com `is_error: true` e a lista do que existe. O modelo lê e avisa a pessoa. Uma exceção derrubaria o agente; uma mensagem vazia o convidaria a inventar.

**E se a descrição da busca for "busca coisas"?** O modelo perde a informação de quando chamar e de como consultar. A descrição de `ferramentas.py` diz o que existe na base e pede palavras-chave, porque é só isso que ele vê: o código, nunca.

**"Quanto é 2 + 2?" usa a calculadora?** Depende da descrição. Dizer "use para qualquer conta" compra previsibilidade ao custo de uma chamada a mais.

**E "diárias de hotel"?** Esta busca compara palavras, e "diárias" não casa com um texto que fala em "hospedagem". O modelo pode tentar outro termo, porque a tool responde que não achou em vez de falhar. O conserto de verdade é buscar por significado (módulo 3).

**`--max-passos 1` numa pergunta que precisa de tool?** O loop para com um erro claro. Sem limite, um agente confuso gastaria até alguém notar.

**Por que os tokens de entrada crescem a cada passo?** Cada passo reenvia tudo: definições das tools, pergunta, pedidos e resultados. Com três passos, a pergunta e as definições são pagas três vezes.

## Na unha ou pronto?

| | Este loop | Tool runner do SDK |
|---|---|---|
| Schema | escrito à mão | gerado dos tipos e da docstring |
| Loop | você controla cada passo | já vem pronto |
| Histórico | você reenvia tudo a cada passo | usa *message threads* (beta): a API guarda a conversa por um tempo e só vai o que é novo, pelo mesmo preço |
| Bom para | aprovação humana, logs e regras próprias | casos comuns, com menos código |

## Ideias para guardar

- **Confirmação de uma tool que apaga arquivos vai no código**, entre o pedido e a execução. No prompt, ela é um pedido educado, que uma injeção ou um engano ignoram. O módulo 9 faz isso com `interrupt`, e o 13 com uma política.
- **Duas tools que alteram o mesmo dado não devem rodar em paralelo**: a ordem passa a ser sorte. Paralelize leituras; escritas, em sequência.
- **50 tools num agente** custam tokens em toda chamada e pioram a escolha, porque as descrições se parecem. Divida por perfil (módulo 13) ou por agente (módulo 9).
