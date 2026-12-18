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

| Arquivo | Papel | Estado |
|---|---|---|
| `ferramentas.py` | Calculadora e clima | Pronto |
| `ferramentas.py` | Busca: função e descrição | **TODO 1** |
| `execucao.py` | Executar e transformar erro em texto | **TODO 2** |
| `loop.py` | O loop do agente | **TODO 3** |
| `execucao.py` | Execução em paralelo | **TODO 4** |
| `cli.py` | CLI e modo `--um-passo` | Pronto |
| `experimentos/com_tool_runner.py` | O mesmo com o loop do SDK | Pronto, para comparar |

Faça na ordem: os TODOs 3 e 4 dependem do 2.

Por que assim:

- **A calculadora não usa `eval()`.** O argumento vem do modelo, que pode ter sido influenciado por um texto malicioso. Trate como entrada de um desconhecido.
- **O loop tem limite de passos.** Sem ele, um agente confuso gasta dinheiro para sempre.
- **`strict: true` nas tools.** Garante o *formato* dos argumentos, como no módulo 1. O valor ainda pode estar errado, então a tool valida.
- **O loop recebe as tools como argumento.** Permite testar com tools falsas e, depois, dar a cada agente só o que ele precisa.

## Como rodar

```bash
cd modulo-02-tool-calling
uv sync
uv run pytest        # vermelho = TODO
```

Com credencial da Anthropic (veja o [README da raiz](../README.md#credenciais)):

```bash
uv run agente "Como está o tempo em Recife?" --um-passo    # funciona antes dos TODOs
uv run agente "Como está o tempo em Recife e em Curitiba?"
uv run agente "Passei 4 dias viajando. Quanto posso gastar com comida no total?"
uv run python experimentos/com_tool_runner.py "Quanto é 17% de 2340?"
```

Para gastar menos, use a variável `AGENTE_MODELO=claude-haiku-5-5`.

## O que testar

1. `--um-passo`: qual é o `stop_reason`? O clima foi consultado de verdade?
2. A pergunta da viagem precisa de busca e conta. Quantos passos levou? Dava para pedir as duas tools juntas?
3. Pergunte o tempo em três cidades antes e depois do TODO 4. Quanto muda?
4. Pergunte o tempo em Manaus, que não existe na base. O que o modelo faz com a mensagem de erro?
5. Troque a descrição da busca por "busca coisas" e pergunte sobre férias. Ele ainda chama a tool? Com que consulta?
6. Pergunte "quanto é 2 + 2?". Ele usa a calculadora? O que na descrição influencia isso?
7. Pergunte sobre "diárias de hotel". A busca falha? O modelo tenta outra palavra ou inventa?
8. Use `--max-passos 1` em uma pergunta que precisa de tool.
9. Compare os tokens de entrada de uma pergunta com 1 passo e de outra com 3.

## Na unha ou pronto?

| | Seu loop | Tool runner do SDK |
|---|---|---|
| Schema | escrito à mão | gerado dos tipos e da docstring |
| Loop | você controla cada passo | já vem pronto |
| Histórico | você reenvia tudo a cada passo | usa *message threads* (beta): a API guarda a conversa por um tempo e só vai o que é novo, pelo mesmo preço |
| Bom para | aprovação humana, logs e regras próprias | casos comuns, com menos código |

## Perguntas para fechar

- Se uma tool apaga arquivos, onde você colocaria a confirmação do usuário: no prompt ou no código? Por quê?
- Duas tools que alteram o mesmo dado podem rodar em paralelo?
- O que acontece com custo e qualidade se você der 50 tools ao agente?
