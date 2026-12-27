# Módulo 6: RAG avançado

Este módulo trata das perguntas que o módulo 5 ainda erra. Cada técnica entra porque existe um tipo de pergunta que falha sem ela.

[base.py](src/rag/base.py) reúne as peças do módulo 5 que são reusadas aqui (estrutura, BM25, RRF, reranker). O que é novo está nos outros arquivos.

## Conceito

| Problema | Técnica | Onde |
|---|---|---|
| O trecho achado está certo, mas a exceção ou o cabeçalho da tabela ficou em outro | **Parent-document**: busca no pequeno, entrega a seção inteira | [pais.py](src/rag/pais.py) |
| "Pagamento em 15 dias", mas de qual contrato? | **Contextual retrieval**: uma frase situa o trecho antes do embedding | [preparo.py](src/rag/preparo.py) |
| A busca entrega 4 trechos mesmo quando nada serve | **Corrective RAG**: confere a busca, reformula ou desiste | [corretivo.py](src/rag/corretivo.py) |
| A resposta diz algo que a fonte não diz | **Self-RAG**: confere a resposta antes de mostrar | [corretivo.py](src/rag/corretivo.py) |
| A resposta depende de fatos em três documentos | **GraphRAG**: segue as ligações entre entidades | [grafo.py](src/rag/grafo.py) |
| Cada pergunta pede um caminho diferente | **Agentic RAG**: o modelo escolhe as buscas | [agente.py](src/rag/agente.py) |
| A informação está em um gráfico | **Multimodal**: busca pela descrição, responde com a imagem | [geracao.py](src/rag/geracao.py) |

Duas ideias se repetem:

- **O texto que você busca não precisa ser o que o modelo lê.** Compare `texto_busca` e `texto` em [tipos.py](src/rag/tipos.py).
- **Dá para pagar o LLM uma vez, na indexação**, em vez de a cada pergunta. Contextos, descrições e grafo ficam gravados em `dados/`.

```
pergunta -> busca do módulo 5 -> nota boa? -> seção inteira + fatos do grafo -> gera -> a fonte sustenta? -> resposta
                  ^                  | não                                       ^             | não
                  +---- reformula ---+ (1 vez)                                   +-- corrige --+ (1 vez)
```

Corrective RAG e Self-RAG aqui são versões simplificadas. No artigo original, o Self-RAG treina o modelo para se avaliar, e o CRAG recorre à busca na web.

## O que foi feito

| Arquivo | Papel | Decisão que vale revisar |
|---|---|---|
| [pais.py](src/rag/pais.py) | Troca o trecho pela seção | Dois trechos da mesma seção viram uma entrada só, na posição do melhor |
| [preparo.py](src/rag/preparo.py) | Gera contextos, descrições e grafo pela API | O documento inteiro vai na parte cacheada: um pedido por seção, documento pago uma vez |
| [corretivo.py](src/rag/corretivo.py) | Corrective RAG e Self-RAG | No máximo uma reformulação e uma correção: sem limite, uma pergunta sem resposta gira para sempre |
| [grafo.py](src/rag/grafo.py) | Busca em largura no grafo | Segue as ligações nos dois sentidos, sem revisitar entidade, e para em 3 saltos |
| [agente.py](src/rag/agente.py) | O modelo escolhe as buscas | As fontes recebem números que valem para a conversa inteira |
| [buscador.py](src/rag/buscador.py) | Junta tudo, com cada técnica ligável | |

**Os arquivos de `dados/` foram escritos pelo Claude durante a montagem do módulo**, para você não precisar de chave. Para gerar os seus pela API: `uv run python experimentos/preparar.py contextos` (ou `imagens`, `grafo`).

## Como rodar

Não precisa de Docker. Os modelos locais são os mesmos do módulo 5.

```bash
uv sync
uv run pytest                              # ou um arquivo só: tests/test_1_pais.py
uv run python experimentos/comparar.py     # sem chave; alguns minutos em CPU

uv run rag "Quem lidera a equipe do sistema que emite o RN-5204?" --so-busca    # sem chave
```

Com chave (`ant auth login` ou `ANTHROPIC_API_KEY`):

```bash
uv run rag "Em que mês a frota gastou mais diesel?"
uv run rag "Quem atende a Autopeças Sul e em quantos dias ela paga?" --agente
```

O modelo padrão é o `claude-opus-5-5`. Para gastar menos: `RAG_MODELO=claude-haiku-5-5`.

## Comparação com o baseline

São 39 perguntas. Um caso acerta quando o contexto entregue tem **tudo** o que a resposta precisa. Em "sem resposta", acerta quando não entrega nada. Cada linha soma uma técnica à anterior.

| Configuração | Total | Contrato | Seção | Ligação | Tabela | Imagem | Simples | Sem resposta | Contexto médio |
|---|---|---|---|---|---|---|---|---|---|
| Módulo 4 | 44% | 5/6 | 5/5 | 3/7 | 0/4 | 0/4 | 4/6 | 0/7 | 1232 car. |
| Módulo 5 | 46% | 5/6 | 5/5 | 2/7 | 0/4 | 0/4 | 6/6 | 0/7 | 890 car. |
| + parent-document | 56% | 5/6 | 5/5 | 2/7 | **4/4** | 0/4 | 6/6 | 0/7 | 1201 car. |
| + contextual retrieval | 59% | **6/6** | 5/5 | 2/7 | 4/4 | 0/4 | 6/6 | 0/7 | 1141 car. |
| + imagens | 69% | 6/6 | 5/5 | 2/7 | 4/4 | **4/4** | 6/6 | 0/7 | 1161 car. |
| + grafo | 82% | 6/6 | 5/5 | **7/7** | 4/4 | 4/4 | 6/6 | 0/7 | 1317 car. |
| + corretivo | 90% | 6/6 | 5/5 | 7/7 | 4/4 | 4/4 | 6/6 | **3/7** | 628 car. |

O que dá para concluir:

- **O parent-document não ajudou onde eu esperava.** As perguntas de "Seção" foram feitas para ele, mas com k=4 o baseline já trazia os pedaços vizinhos. O ganho veio das tabelas, que voltaram a ter cabeçalho.
- **O contextual retrieval ganhou uma pergunta só.** São apenas três contratos. O problema cresce com o número de documentos parecidos.
- **O corretivo não sabe se a resposta existe, só se o assunto combina.** Ele barra lasanha, mas deixa passar "Qual a multa do contrato com a Padaria Digital?", que se parece com contratos reais. Nenhum corte resolve: essa tirou nota -4,0, praticamente a mesma da pergunta sobre creche, que tem resposta, e a da filial de Manaus (que não existe) tirou -2,7. Quem deve segurar esses casos é a geração, com a instrução de dizer que não encontrou.
- **O corretivo também cortou o contexto pela metade** sem perder nenhuma resposta.

### Leia com desconfiança

- A mesma pessoa escreveu documentos, grafo, descrições e perguntas. Os 7/7 do grafo e 4/4 das imagens mostram que **a técnica alcança a informação**, não que uma extração automática seria tão boa.
- São 4 a 7 perguntas por tipo: uma a mais ou a menos muda muito a porcentagem.
- Mede-se o contexto, não a resposta. Self-RAG e agente não aparecem na tabela porque só fazem efeito com o LLM. Medir respostas é assunto do módulo 7.
- A reformulação do corretivo usa a API e ficou desligada aqui. Ligada, pode recuperar perguntas mal escritas ou deixar passar mais lixo.
- A linha "Módulo 5" não tem o filtro por metadados nem a reescrita de consulta.

## Pipeline ou agente?

| | Pipeline | Agente |
|---|---|---|
| Chamadas ao LLM | 2 no caso comum, até 5 | de 1 a 6, varia |
| Custo e tempo | previsíveis | dependem da pergunta |
| Pergunta composta | uma busca só | divide em várias |
| Quando errar | olhe cada etapa | leia o histórico de buscas |

Comece pelo pipeline. O agente compensa quando as perguntas variam tanto que nenhum caminho fixo serve.

## Para revisar

Medido aqui, sem chave. O que usa a API está marcado.

**"Qual o custo por entrega na filial de Recife?" O que falta no módulo 5?** O cabeçalho. A tabela foi cortada em dois trechos: um tem os nomes das colunas, e o outro começa em "Joinville | 12.940..." e tem a linha de Recife. O modelo vê "R$ 23,60" sem saber que é custo por entrega. No avançado, o trecho é trocado pela seção, e a tabela chega inteira.

O grafo também entra nessa resposta, com fatos sobre a equipe que fica em Recife. Não atrapalha, mas é contexto pago à toa: ele casa nomes, não intenção.

**Qual o melhor corte para o corretivo?**

| Corte | Com resposta | Sem resposta | Total |
|---|---|---|---|
| -6 (padrão) | 32/32 | 3/7 | 35/39 |
| -3 | 30/32 (perde a creche e os motoristas de Goiânia) | 5/7 | 35/39 |
| 0 | 24/32 | 6/7 | 30/39 |

De -6 para -3, o total é o mesmo: ganha duas recusas e perde duas respostas. Fica o -6, porque a geração ainda pode dizer "não encontrei", mas ninguém recupera um trecho que foi jogado fora.

**A nota é estável?** Não exatamente. O reranker é quantizado em int8, e a nota muda um pouco conforme os trechos que vão no mesmo lote: "Tem seguro de vida para os funcionários?" tira -5,89 junto dos outros e -6,12 sozinho. Fica dos dois lados do corte. Por isso esta tabela diz 3/7 e o módulo 7 mede 4/7 com a mesma configuração. Um corte nunca deve ser lido com duas casas decimais.

**"O que a equipe da Helena cuida?" Por que o grafo não ajuda?** Porque `encontrar_entidades` procura o nome inteiro, e no grafo ela é "Helena Duarte". Com "Quais sistemas estão sob a liderança de Helena Duarte?", ele traz Bússola e Farol. Sistemas reais usam um modelo ou embeddings para casar os nomes.

**Quantos saltos no grafo?** Para "De quem é o RN-5204?":

| Saltos | Fatos | O que aparece |
|---|---|---|
| 1 | 1 | Bússola emite o código |
| 2 | 5 | + a equipe Atlas, e outros dois códigos |
| 3 | 9 | + **Helena Duarte lidera a Atlas**, o plantão, a cidade |

Quem lidera só aparece no terceiro. Junto vêm fatos que ninguém pediu, e a cada salto o conjunto cresce mais: este grafo inteiro tem 36 fatos, e 3 saltos já trazem um quarto dele.

**Pipeline ou agente na pergunta composta? E o grafo gerado pela API?** Não medidos. No segundo, vale procurar a ligação entre Bússola e RN-5204: ela junta dois documentos, e a extração lê um por vez.

## Próximo passo

Módulo 7 (Evals): aqui medimos a busca com uma régua simples. Falta medir a resposta.
