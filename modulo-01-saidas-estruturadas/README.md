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

| Arquivo | Papel |
|---|---|
| [schema.py](src/extrator/schema.py) | O contrato em Pydantic, com a regra da faixa salarial |
| [prompts.py](src/extrator/prompts.py) | System, template e exemplos (few-shot) |
| [llm.py](src/extrator/llm.py) | Chamada única; checa recusa e corte antes de tudo |
| [ingenuo.py](src/extrator/ingenuo.py) | Abordagem 1: pede JSON no prompt |
| [estruturado.py](src/extrator/estruturado.py) | Abordagem 2: manda o schema para a API |
| [extrair.py](src/extrator/extrair.py) | Abordagem 3: valida e tenta de novo, mostrando o erro |
| [cli.py](src/extrator/cli.py) | Extrai um arquivo ou compara uma pasta |
| [ts/extrator.ts](ts/extrator.ts) | O mesmo com Zod, para comparar |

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
uv run pytest
```

Com credencial da Anthropic (veja o [README da raiz](../README.md#credenciais)):

```bash
uv run extrator exemplos/1-facil.txt                            # ingênuo
uv run extrator exemplos/1-facil.txt --abordagem retry --few-shot
uv run extrator exemplos                                        # compara as três em tudo
```

Para gastar menos, troque o modelo com a variável `EXTRATOR_MODELO=claude-haiku-5-5`.

Versão TypeScript:

```bash
cd ts
npm install
npm run extrair -- ../exemplos/1-facil.txt
```

## Para revisar

As saídas dependem da API e **não foram medidas aqui**. Abaixo está o que observar em cada exemplo e por que o código foi escrito assim.

**`1-facil.txt`: se as três abordagens acertam, o que as caras compram?** Garantia. A ingênua acerta quase sempre e falha no dia em que o modelo escreve "Aqui está o JSON:" antes da chave. O [test_0_base.py](tests/test_0_base.py) lista os jeitos de quebrar.

**`2-informal.txt`: o que o few-shot muda?** Os casos ambíguos. Os exemplos em `prompts.py` mostram salário abreviado ("9k" vira 9000), sigla que vira nome ("ts" vira TypeScript), senioridade ausente e empresa não citada. É o mesmo tipo de dificuldade deste anúncio ("8 e meio", "k8s"), sem repetir o texto dele. Só com exemplos completos, o modelo aprenderia a sempre preencher.

**`3-contraditorio.txt`: o que acontece quando o anúncio é que está errado?** O retry pressiona o modelo a passar na validação. Ele pode inverter os valores ou apagar um deles, e nos dois casos a contradição do original some. Aqui o retry **piora** o resultado. Em produção, o contrato teria um campo `inconsistencias: list[str]`, para o modelo relatar em vez de "consertar".

**`4-injecao.txt`: por que o schema limita o estrago?** Com structured output não existe campo para um poema: a saída só pode ser uma vaga. O atacante ainda pode mentir **dentro** dos campos (um salário falso). Forma garantida não é conteúdo confiável.

**E sem `nao_informado`?** O enum obrigaria a escolher júnior, pleno ou sênior, e a escolha viria sem aviso. Dê sempre uma saída honesta.

**Um campo `raciocinio` primeiro ou por último?** Primeiro. O modelo escreve na ordem do schema: por último, o campo vira justificativa de algo já decidido. É a mesma razão pela qual o juiz do módulo 7 escreve `motivo` antes do veredito.

**Quem gasta mais tokens de entrada?** O ingênuo leva o schema escrito no prompt; o estruturado o manda à parte, e a API o transforma em prompt por dentro. Os dois pagam pelo schema. A CLI mostra os números.

## Ideias para guardar

- **Forma garantida ainda precisa de validação** porque o JSON Schema não sabe que o mínimo não passa do máximo. E porque recusa e corte por `max_tokens` quebram a garantia: por isso `llm.py` confere o motivo da parada antes de ler o texto.
- **O retry piora** quando o erro está no dado, e não no modelo: ele é pressionado a mentir para passar. Repetir sem mostrar o erro também não ajuda, é só tentar a sorte.
- **Para saber se o few-shot ajudou**, compare com e sem em dezenas de anúncios com gabarito, campo a campo. Um exemplo só não prova nada (módulo 7).
