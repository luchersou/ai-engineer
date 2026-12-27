# Módulo 7: Avaliação (Evals)

Até aqui, "melhorou" queria dizer "a pergunta que eu testei deu certo". Este módulo troca isso por números que se repetem: um conjunto fixo de perguntas, métricas para a busca e para a resposta, e um portão no CI que impede uma piora de passar sem ninguém ver.

O RAG avaliado é o do módulo 6, que já tem as configurações `modulo4`, `modulo5` e `avancado`. O módulo 7 o importa direto da pasta dele (veja `[tool.uv.sources]` no `pyproject.toml`), então **o que mudar lá aparece aqui na hora**.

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
| recall@k | O modelo vai ver tudo o que precisa? | `recall_em_k` |
| MRR | Quão cedo vem o primeiro acerto? | `rank_reciproco` |
| nDCG@k | Os relevantes estão em cima? | `ndcg_em_k` |
| precisão de contexto | Tem lixo antes do que importa? (fórmula do RAGAS) | `precisao_de_contexto` |
| completo | Todas as evidências chegaram? (a régua do módulo 6) | `avaliar_busca` |
| recall@10 | Estava entre os candidatos, antes do corte? | `avaliar_busca` |
| abstenção | Nas `sem_resposta`, a busca devolveu nada? | `avaliar_busca` |

As colunas "@4" medem a lista que o modelo recebe com k=4. Com grafo e parent-document, ela pode ter mais de 4 itens.

**Recall@4 baixo e recall@10 alto** quer dizer que o trecho foi achado e cortado: o problema é a ordem, não a busca.

### Métricas de resposta (com chave)

São as três do RAGAS, mais a correção. Estão escritas à mão para você ver a conta: a biblioteca `ragas` faz o mesmo, mas esconde a conta.

| Métrica | Como | Pega |
|---|---|---|
| correção | Juiz compara com a referência, seguindo uma rubrica | Resposta errada, incompleta, recusa indevida |
| fidelidade | Quebra a resposta em afirmações e confere cada uma nas fontes (`fidelidade`) | Invenção, mesmo quando "parece certa" |
| relevância | O juiz escreve 3 perguntas que a resposta responde; o embedding compara com a original | Resposta que foge do assunto |
| precisão de contexto | O juiz diz quais fontes ajudam; mesma conta da precisão de contexto da busca | Busca que traz lixo |

Correção e fidelidade são independentes. Uma resposta pode ser **fiel e errada** (copiou o contrato errado) ou **certa e infiel** (acertou com conhecimento geral, sem apoio nas fontes).

### LLM-as-judge: confie, mas confira

Um modelo julgando outro é barato e escala, mas tem vícios conhecidos:

| Vício | O que fazer | Onde |
|---|---|---|
| Decide primeiro, justifica depois | `motivo` vem antes do veredito no schema | [juiz.py](src/evals/juiz.py) |
| Prefere a resposta da primeira posição | Pergunta nas duas ordens; se discordar, é empate | `comparar_pareado` |
| Prefere a resposta mais longa | A rubrica diz que tamanho não é qualidade | `escolher_melhor` |
| Obedece instruções dentro da resposta | Resposta e fontes vão entre tags, como dados | todas |
| Erra, simplesmente | Compare com rótulos humanos antes de confiar | `evals calibrar` |

[calibracao.json](dados/calibracao.json) tem 14 respostas rotuladas por uma pessoa, com erros sutis de propósito: unidade trocada, metade da resposta, um passo inventado. Se o juiz não concorda com elas, as notas dele não valem nada.

### Evals no CI

[.github/workflows/evals.yml](../.github/workflows/evals.yml) tem dois jobs:

- **busca**: roda a cada push que mexe nos módulos 6 ou 7. Determinística, sem chave. Reprova se alguma métrica cair mais que a tolerância em relação a [dados/baseline.json](dados/baseline.json) ([regressao.py](src/evals/regressao.py)).
- **respostas**: só quando você aciona na aba Actions. Gasta API e varia de rodada para rodada, então gera um relatório em vez de reprovar.

Por que a separação: um portão que fica vermelho por acaso ensina o time a ignorá-lo.

## O que foi feito

| Arquivo | Papel | Decisão que vale revisar |
|---|---|---|
| [metricas.py](src/evals/metricas.py) | recall, MRR, nDCG, precisão, concordância e kappa | Funções puras, sem LLM: dá para conferir na mão |
| [juiz.py](src/evals/juiz.py) | As chamadas ao juiz, fidelidade e comparação pareada | Compara nas duas ordens; se discordar, é empate |
| [regressao.py](src/evals/regressao.py) | O portão do CI | Métrica que **sumiu** também reprova |
| [executar.py](src/evals/executar.py) | Roda busca, geração e julgamento | Só depende de `buscar(pergunta, k).trechos`: o módulo 8 usa a mesma suíte |
| [golden.json](dados/golden.json), [golden-informal.json](dados/golden-informal.json) | As perguntas, e cinco do jeito que as pessoas escrevem | |

**O golden e a calibração foram escritos pelo Claude**, a partir dos documentos. O teste `test_golden_coerente_com_os_documentos` confere que toda evidência existe de fato.

## Como rodar

```bash
uv sync
uv run pytest                          # ou um arquivo só: tests/test_1_recall_mrr.py

uv run evals busca                     # sem chave; ~3 min em CPU
uv run evals busca --detalhe           # recall e MRR por tipo de pergunta
uv run evals busca --informal          # as perguntas com gíria e pressa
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

No CI do GitHub, o `baseline.json` já faz parte do repositório. Para o job de respostas, cadastre o secret `ANTHROPIC_API_KEY`.

## Resultados da busca

32 perguntas com resposta. Abstenção nas 7 sem resposta.

| Config | recall@4 | completo | MRR | nDCG@4 | precisão ctx | recall@10 | abstenção | contexto |
|---|---|---|---|---|---|---|---|---|
| Módulo 4 | 0,57 | 0,53 | 0,47 | 0,49 | 0,45 | 0,66 | 0,00 | 1232 car. |
| Módulo 5 | 0,62 | 0,56 | 0,55 | 0,58 | 0,53 | 0,65 | 0,00 | 890 car. |
| Avançado | 1,00 | 1,00 | 0,88 | 0,90 | 0,87 | 1,00 | 0,57 | 636 car. |

O que dá para concluir:

- **O módulo 5 ganhou mais em ordem do que em cobertura.** O recall subiu 5 pontos; o MRR e o nDCG subiram 8 a 9. É o reranker trabalhando.
- **"Completo" é uma régua dura.** Recall 0,62 e completo 0,56: muitas perguntas acham parte das evidências. Para o usuário, meia resposta costuma ser resposta errada.
- **Nos contratos, o MRR do módulo 5 caiu** (0,39 para 0,31) com o mesmo recall. A evidência continua chegando, mas mais para baixo. Sem MRR, essa piora passaria despercebida.
- **O avançado chega a 1,00 de recall, e isso pede desconfiança.** Ele acha tudo porque o grafo e as descrições foram escritos por quem escreveu as perguntas. O número que ainda informa é o MRR (0,88): nos contratos ele é só 0,50, porque os fatos do grafo vêm antes do trecho certo.
- **Abstenção zero nos módulos 4 e 5, e 0,57 no avançado.** Sem o corretivo, a busca sempre devolve alguma coisa. Quem precisa dizer "não sei" é a geração, e isso só aparece em `evals julgar`.

### Leia com desconfiança

- **Evidência por texto é uma aproximação.** Um trecho que diz a mesma coisa com outras palavras conta como erro. Um trecho que contém "Recife" por outro motivo conta como acerto.
- **São 4 a 7 perguntas por tipo.** Uma pergunta muda o tipo em 14 a 25 pontos. Por isso a tolerância do CI existe, e por isso comparar por tipo pede cuidado.
- **O golden foi escrito por quem escreveu os documentos.** Perguntas de usuários de verdade são mais vagas, têm erros de digitação e misturam assuntos. O próximo passo de um golden de verdade é coletar perguntas reais.
- **O juiz também erra.** As notas de `julgar` só valem na medida em que `calibrar` concorda com você.
- **Fidelidade com imagem:** o juiz confere contra a descrição da imagem, não contra o gráfico.

## Para revisar

A busca foi medida aqui. Tudo o que envolve o juiz precisa de chave e **não foi medido**.

**Onde o recall@10 é maior que o recall@4?** No módulo 4, em `ligacao-1`, `ligacao-2`, `ligacao-5` e `simples-2` ("Posso levar minha esposa na viagem?"): o trecho foi achado e ficou abaixo do 4º. No módulo 5, `simples-2` já entra, e sobram só as de ligação. É o reranker consertando ordem. Nas de ligação ele não ajuda, porque falta juntar documentos.

**O portão pega uma piora de verdade?** Com o `TAMANHO` dos trechos do módulo 6 em 200, no lugar de 400:

| | recall@4 | completo | MRR | nDCG@4 | Portão |
|---|---|---|---|---|---|
| Módulo 4 | 0,57 → 0,48 | 0,53 → 0,41 | 0,47 → 0,42 | 0,49 → 0,44 | **reprova, nas quatro** |
| Módulo 5 | 0,62 → 0,61 | 0,56 → 0,56 | 0,55 → 0,57 | 0,58 → 0,58 | passa |

"Completo" caiu mais, porque trecho menor traz metade da resposta. O módulo 5 quase não sentiu: o reranker põe os pedaços certos em cima. Uma mudança que parece um detalhe quebra uma configuração e não a outra, e sem o portão só se saberia pelos usuários.

**Quem pega "acrescentou um passo que não está nos documentos"?** A fidelidade, não a correção. A rubrica de correção diz que um fato a mais só reprova se contradisser a referência. Apertar essa regra faria reprovar respostas boas que explicam melhor. Duas métricas, dois defeitos.

**Quanto as notas do juiz variam?** Rode `julgar` duas vezes e compare. Se variam 5 pontos, uma tolerância de 2 no CI daria vermelho por sorteio. É por isso que o job de respostas gera um relatório, em vez de reprovar. (Não medido.)

**Por que perguntar nas duas ordens no `pareado`?** Porque com uma ordem só, um juiz que sempre prefere a primeira posição daria um placar bonito e sem significado. Os "inconsistentes" são a medida desse vício.

**Quando a acurácia do juiz engana?** Quando quase tudo é "correta". Um juiz que aprova tudo acerta 90% se 90% estiver certo, sem ler nada. O **kappa de Cohen** desconta o acerto por acaso: nesse caso ele dá 0. `evals calibrar` mostra os dois.

**E com perguntas de gente de verdade?** `evals busca --informal`, cinco perguntas ("autopeças sul paga em qnto tempo msm?"):

| | Golden | Informal |
|---|---|---|
| Módulo 5, recall@4 | 0,62 | 0,40 |
| Avançado, recall@4 | 1,00 | **0,60** |

O avançado que "acertava tudo" perde duas em cinco: "deletei sem querer um negócio do repositório, já era?" e "levaram meu note no metrô, socorro". As causas são diferentes:

- **Arquivo apagado:** a busca acha o trecho certo em 1º, mas com nota -6,7, e o corretivo o joga fora (corte em -6). O módulo 5, que não tem corretivo, acerta essa. A mesma peça que ensina o sistema a dizer "não sei" o faz desistir de perguntas mal escritas.
- **Notebook roubado:** "note" e "levaram" não se parecem com nada do documento, e o trecho certo nem chega aos 10 primeiros.

A reescrita da pergunta (módulo 5) é a candidata a conserto nas duas, e agora há um número para dizer se funcionou. Em produção, é por aqui que se começa: coletar perguntas reais.

## Próximo passo

Módulo 8 (LangChain): refazer o RAG do módulo 5 com o framework. Com esta suíte, dá para provar que a versão nova não ficou pior.
