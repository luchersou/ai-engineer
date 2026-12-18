# Módulo 1: Prompt Engineering e Saídas Estruturadas

Um extrator que lê anúncios de vaga em texto livre e devolve JSON validado. São três abordagens lado a lado, da ingênua à robusta.

## Conceito

**Um LLM devolve texto, e o seu código precisa de dados.** Este módulo trata da ponte entre os dois.

| Abordagem | Garante a forma? | Garante o sentido? | Quando falha |
|---|---|---|---|
| Pedir JSON no prompt | Não | Não | Você descobre no parse |
| Structured output | Sim | Não | O JSON é válido, mas o conteúdo pode estar errado |
| Structured output + validação + retry | Sim | Só as regras que você escrever | O modelo vê o erro e corrige |

**Forma** é "salário é número ou null". **Sentido** é "o mínimo não passa do máximo". JSON Schema só expressa a forma. Structured output também não impede o modelo de inventar um valor válido, e não vale quando a resposta é recusada ou cortada.

Técnicas de prompt usadas aqui:

- **System prompt:** papel e regras fixas, separados do dado que muda a cada chamada.
- **Template com tags:** `<anuncio>...</anuncio>` mostra ao modelo onde começa e termina o dado. Ajuda contra prompt injection, mas não resolve sozinho (módulo 13).
- **Few-shot:** exemplos resolvidos antes do caso real. Valem mais nos casos ambíguos, e custam tokens em toda chamada.
- **Chain-of-thought:** raciocinar antes de responder. O "pense passo a passo" no prompt ficou menos necessário: os modelos atuais já raciocinam sozinhos, e você regula com `effort`. Aqui usamos `low`, porque extrair é simples.

## O que foi feito

| Arquivo | Papel | Estado |
|---|---|---|
| `schema.py` | O contrato em Pydantic | **TODO 1**: regra da faixa salarial |
| `prompts.py` | System, template e exemplos | **TODO 2**: few-shot |
| `llm.py` | Chamada única, checa recusa e corte | Pronto |
| `ingenuo.py` | Abordagem 1 | Pronto |
| `estruturado.py` | Abordagem 2 | **TODO 3** |
| `extrair.py` | Validação e retry | **TODO 4** |
| `cli.py` | Extrai um arquivo ou compara uma pasta | Pronto |
| `ts/extrator.ts` | O mesmo com Zod | Pronto, para comparar |

Por que assim:

- **`ingenuo.gerar` e `estruturado.gerar` têm a mesma assinatura.** Dá para trocar um pelo outro e medir só o efeito da técnica.
- **O schema é a única fonte da verdade.** Ele gera o que vai para a API e valida o que volta.
- **Existe a opção `nao_informado`.** Sem uma saída honesta, o modelo é obrigado a chutar.
- **O retry tem limite e mostra o erro.** Repetir igual é torcer. Sem limite, um caso impossível vira conta infinita.

Pydantic e Zod:

| | Pydantic | Zod |
|---|---|---|
| Opcional | `str \| None` | `z.string().nullable()` |
| Lista fechada | `Literal["a", "b"]` | `z.enum(["a", "b"])` |
| Regra de sentido | `@model_validator` | `.refine()` |
| Tipo estático | a própria classe | `z.infer<typeof Vaga>` |

## Como rodar

```bash
cd modulo-01-saidas-estruturadas
uv sync
uv run pytest        # vermelho = TODO
```

Com credencial da Anthropic (veja o [README da raiz](../README.md#credenciais)):

```bash
uv run extrator exemplos/1-facil.txt                            # ingênuo
uv run extrator exemplos/1-facil.txt --abordagem retry --few-shot
uv run extrator exemplos                                        # compara as três em tudo
```

Para gastar menos, troque o modelo com a variável `EXTRATOR_MODELO=claude-haiku-5-5`.

Versão TypeScript (contém uma solução do TODO 1, então faça o seu antes):

```bash
cd ts
npm install
npm run extrair -- ../exemplos/1-facil.txt
```

## O que testar

1. `1-facil.txt` nas três abordagens. Se todas acertam, o que você ganhou com as mais caras?
2. `2-informal.txt` com e sem `--few-shot`. O que muda em "8 e meio", "k8s" e na senioridade?
3. `3-contraditorio.txt` com `--abordagem retry`. O anúncio está errado, não o modelo. Como ele "conserta" a faixa para passar na validação? Isso é bom? O que você mudaria no contrato?
4. `4-injecao.txt` no ingênuo e no estruturado. Saiu um poema? Por que o schema limita o estrago?
5. Remova `nao_informado` da senioridade e rode o `2-informal.txt`. O que o modelo inventa?
6. Crie um campo `raciocinio: str` como **primeiro** campo do schema, depois como último. Muda o resultado? Por que a ordem importa?
7. Compare os tokens de entrada do ingênuo e do estruturado.

## Perguntas para fechar

- Se a forma é garantida, por que ainda validar?
- Quando o retry piora o resultado em vez de melhorar?
- Como você mediria se o few-shot ajudou de verdade, sem olhar um exemplo só? (É o assunto do módulo 7.)
