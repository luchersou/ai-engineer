# Módulo 7: Avaliação (Evals)

Até aqui, "melhorou" queria dizer "a pergunta que eu testei deu certo". Este módulo troca isso por números que se repetem: um conjunto fixo de perguntas, métricas para a busca e para a resposta, e um portão no CI que impede uma piora de passar sem ninguém ver.

O RAG avaliado é o do módulo 6, que já tem as configurações `modulo4`, `modulo5` e `avancado`. O módulo 7 o importa direto da pasta dele (veja `[tool.uv.sources]` no `pyproject.toml`), então **o que você resolver lá aparece aqui na hora**.

## Conceito

### Avalie em camadas

```
golden dataset -> busca -> métricas de busca      (sem LLM, segundos, toda hora)
                     \-> geração -> métricas de resposta   (LLM-as-judge, custa, de vez em quando)
                                \-> custo e latência        (medidos de graça junto)
```

Separar busca e resposta responde à primeira pergunta de todo bug de RAG: **o erro foi não achar ou não usar?** Se o recall está alto e a resposta está errada, mexer na busca não adianta.

### Golden dataset

[golden.json](dados/golden.json) tem 39 perguntas, as mesmas do módulo 6, agora com a resposta certa:

| Campo | Para quê |
|---|---|
| `resposta` | A referência. O juiz compara a resposta do RAG com ela |
| `evidencias` | Trechos de texto que o contexto **precisa** ter. É o que permite medir a busca sem LLM |
| `arquivo` | A evidência só vale vinda deste arquivo ("15 dias" aparece em mais de um contrato) |
| `juntos` | Tabela: o número só vale no mesmo trecho que o cabeçalho |

As 7 perguntas `sem_resposta` medem outra coisa: **o sistema sabe dizer "não sei"?**

### Métricas de busca (sem chave)

| Métrica | Pergunta que responde | Onde |
|---|---|---|
| recall@k | O modelo vai ver tudo o que precisa? | TODO 1 |
| MRR | Quão cedo vem o primeiro acerto? | TODO 1 |
| nDCG@k | Os relevantes estão em cima? | TODO 2 |
| precisão de contexto | Tem lixo antes do que importa? (fórmula do RAGAS) | TODO 3 |
| completo | Todas as evidências chegaram? (a régua do módulo 6) | pronto |
| recall@10 | Estava entre os candidatos, antes do corte? | pronto |
| abstenção | Nas `sem_resposta`, a busca devolveu nada? | pronto |

As colunas "@4" medem a lista que o modelo recebe com k=4. Com grafo e parent-document, ela pode ter mais de 4 itens.

**Recall@4 baixo e recall@10 alto** quer dizer que o trecho foi achado e cortado: o problema é a ordem, não a busca.

### Métricas de resposta (com chave)

São as três do RAGAS, mais a correção. Estão escritas à mão para você ver a conta: a biblioteca `ragas` faz o mesmo, mas esconde a conta.

| Métrica | Como | Pega |
|---|---|---|
| correção | Juiz compara com a referência, seguindo uma rubrica | Resposta errada, incompleta, recusa indevida |
| fidelidade | Quebra a resposta em afirmações e confere cada uma nas fontes (TODO 4) | Invenção, mesmo quando "parece certa" |
| relevância | O juiz escreve 3 perguntas que a resposta responde; o embedding compara com a original | Resposta que foge do assunto |
| precisão de contexto | O juiz diz quais fontes ajudam; mesma conta do TODO 3 | Busca que traz lixo |

Correção e fidelidade são independentes. Uma resposta pode ser **fiel e errada** (copiou o contrato errado) ou **certa e infiel** (acertou com conhecimento geral, sem apoio nas fontes).

### LLM-as-judge: confie, mas confira

Um modelo julgando outro é barato e escala, mas tem vícios conhecidos:

| Vício | O que fazer | Onde |
|---|---|---|
| Decide primeiro, justifica depois | `motivo` vem antes do veredito no schema | [juiz.py](src/evals/juiz.py) |
| Prefere a resposta da primeira posição | Pergunta nas duas ordens; se discordar, é empate | TODO 5 |
| Prefere a resposta mais longa | A rubrica diz que tamanho não é qualidade | `escolher_melhor` |
| Obedece instruções dentro da resposta | Resposta e fontes vão entre tags, como dados | todas |
| Erra, simplesmente | Compare com rótulos humanos antes de confiar | `evals calibrar` |

[calibracao.json](dados/calibracao.json) tem 14 respostas rotuladas por uma pessoa, com erros sutis de propósito: unidade trocada, metade da resposta, um passo inventado. Se o juiz não concorda com elas, as notas dele não valem nada.

### Evals no CI

[.github/workflows/evals.yml](../.github/workflows/evals.yml) tem dois jobs:

- **busca**: roda a cada push que mexe nos módulos 6 ou 7. Determinística, sem chave. Reprova se alguma métrica cair mais que a tolerância em relação a [dados/baseline.json](dados/baseline.json) (TODO 6).
- **respostas**: só quando você aciona na aba Actions. Gasta API e varia de rodada para rodada, então gera um relatório em vez de reprovar.

Por que a separação: um portão que fica vermelho por acaso ensina o time a ignorá-lo.

## O que foi feito

Prontos: golden, evidências por trecho, juiz (todas as chamadas), medição de custo, executores, CLI e workflow. Ficaram 6 TODOs:

| # | Arquivo | O que fazer |
|---|---|---|
| 1 | [metricas.py](src/evals/metricas.py) | recall@k e rank recíproco |
| 2 | [metricas.py](src/evals/metricas.py) | nDCG@k |
| 3 | [metricas.py](src/evals/metricas.py) | Precisão de contexto do RAGAS |
| 4 | [juiz.py](src/evals/juiz.py) | Fidelidade: afirmações apoiadas / total |
| 5 | [juiz.py](src/evals/juiz.py) | Comparação pareada sem viés de posição |
| 6 | [regressao.py](src/evals/regressao.py) | Portão de regressão do CI |

Os TODOs 1 a 3 destravam `evals busca`. Para a config `avancado` rodar, os TODOs do módulo 6 precisam estar feitos; até lá ela aparece como "pulado".

**O golden e a calibração foram escritos pelo Claude**, a partir dos documentos. O teste `test_golden_coerente_com_os_documentos` confere que toda evidência existe de fato.

## Como rodar

```bash
uv sync
uv run pytest                          # ou tests/test_1_recall_mrr.py, um TODO por vez

uv run evals busca                     # sem chave; ~3 min em CPU
uv run evals busca --detalhe           # recall e MRR por tipo de pergunta
uv run evals ci --salvar-baseline      # grava dados/baseline.json (faça commit dele)
uv run evals ci                        # compara com o baseline; sai com erro se piorou
```

Com chave (`ant auth login` ou `ANTHROPIC_API_KEY`):

```bash
uv run evals calibrar                          # 14 chamadas: confira o juiz PRIMEIRO
uv run evals gerar --config modulo5            # 2 perguntas por tipo = 14 respostas
uv run evals julgar --config modulo5           # ~5 chamadas por resposta
uv run evals gerar --config modulo4
uv run evals pareado modulo4 modulo5           # 2 chamadas por pergunta
```

`gerar` e `julgar` são separados de propósito: as respostas ficam em `resultados/`, e você pode trocar o juiz ou a rubrica sem pagar a geração de novo.

Para gastar menos: `RAG_MODELO=claude-haiku-5-5` (quem responde) e `EVALS_JUIZ=claude-haiku-5-5` (quem julga). `--por-tipo 0` usa as 39 perguntas.

Para o CI no GitHub: o repositório ainda não é git. Depois de `git init` e de subir para o GitHub, faça commit do `baseline.json` e, para o job de respostas, cadastre o secret `ANTHROPIC_API_KEY`.

## Resultados da busca

> Contém spoilers: faça os TODOs 1 a 3 antes, se quiser descobrir sozinho.

32 perguntas com resposta. Abstenção nas 7 sem resposta.

| Config | recall@4 | completo | MRR | nDCG@4 | precisão ctx | recall@10 | abstenção | contexto |
|---|---|---|---|---|---|---|---|---|
| Módulo 4 | 0,57 | 0,53 | 0,47 | 0,49 | 0,45 | 0,66 | 0,00 | 1232 car. |
| Módulo 5 | 0,62 | 0,56 | 0,55 | 0,58 | 0,53 | 0,65 | 0,00 | 890 car. |
| Avançado | ? | ? | ? | ? | ? | ? | ? | ? |

A última linha é sua: preencha depois dos TODOs do módulo 6.

O que dá para concluir:

- **O módulo 5 ganhou mais em ordem do que em cobertura.** O recall subiu 5 pontos; o MRR e o nDCG subiram 8 a 9. É o reranker trabalhando.
- **"Completo" é uma régua dura.** Recall 0,62 e completo 0,56: muitas perguntas acham parte das evidências. Para o usuário, meia resposta costuma ser resposta errada.
- **Nos contratos, o MRR do módulo 5 caiu** (0,39 para 0,31) com o mesmo recall. A evidência continua chegando, mas mais para baixo. Sem MRR, essa piora passaria despercebida.
- **Abstenção zero nos dois.** Sem o corretivo, a busca sempre devolve alguma coisa. Quem precisa dizer "não sei" é a geração, e isso só aparece em `evals julgar`.

### Leia com desconfiança

- **Evidência por texto é uma aproximação.** Um trecho que diz a mesma coisa com outras palavras conta como erro. Um trecho que contém "Recife" por outro motivo conta como acerto.
- **São 4 a 7 perguntas por tipo.** Uma pergunta muda o tipo em 14 a 25 pontos. Por isso a tolerância do CI existe, e por isso comparar por tipo pede cuidado.
- **O golden foi escrito por quem escreveu os documentos.** Perguntas de usuários de verdade são mais vagas, têm erros de digitação e misturam assuntos. O próximo passo de um golden de verdade é coletar perguntas reais.
- **O juiz também erra.** As notas de `julgar` só valem na medida em que `calibrar` concorda com você.
- **Fidelidade com imagem:** o juiz confere contra a descrição da imagem, não contra o gráfico.

## O que testar

1. Rode `evals busca --detalhe` e procure um tipo com recall@10 maior que recall@4. Quantas posições a evidência caiu? Use `--so-busca` no módulo 6 para ver.
2. No módulo 6, mude `TAMANHO` em `buscador.py` de 400 para 200 e rode `evals ci`. O portão pegou? Qual métrica caiu mais? Volte para 400.
3. Rode `evals calibrar`. O caso "acrescentou um passo que não está nos documentos" provavelmente vai discordar de você: a rubrica de correção diz que fato a mais não reprova. Quem deveria pegar esse erro? Mude a rubrica e veja o que mais muda.
4. Com `EVALS_JUIZ=claude-haiku-5-5`, rode `calibrar` de novo. A concordância cai? Em que tipo de erro?
5. Rode `evals pareado modulo4 modulo5` e conte os inconsistentes. Depois, troque `comparar_pareado` por uma chamada só (sem a volta) e rode de novo. O placar mudou?
6. Rode `julgar` duas vezes seguidas na mesma config. As notas são iguais? Quanto variam? Que tolerância isso pede no CI?
7. Desafio: a acurácia de `concordancia` engana quando quase tudo é "correta". Implemente o kappa de Cohen, que desconta a concordância por acaso.
8. Desafio: escreva 5 perguntas novas no golden, do jeito que um funcionário escreveria (vagas, com gíria). Como fica o recall?

## Próximo passo

Módulo 8 (LangChain): refazer o RAG do módulo 5 com o framework. Com esta suíte, dá para provar que a versão nova não ficou pior.
