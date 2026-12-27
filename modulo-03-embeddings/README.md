# Módulo 3: Embeddings e Bancos Vetoriais

Uma busca por significado em uma base de textos. "Quanto posso gastar com comida viajando?" encontra "O limite de refeição em viagem a trabalho é de R$ 120 por dia", sem ter nenhuma dessas palavras-chave em comum.

Roda inteiro na sua máquina, sem chave de API.

## Conceito

**Embedding** é um texto transformado em uma lista de números (um vetor), de forma que textos com sentido parecido fiquem perto um do outro. Um modelo treinado para isso faz a conversão. Os números isolados não significam nada; só a comparação entre vetores **do mesmo modelo** significa.

**Três formas de comparar:**

| Medida | O que olha | Mais parecido | pgvector |
|---|---|---|---|
| Cosseno | Só a direção | maior | `<=>` (devolve a distância: 1 - cosseno) |
| Produto escalar | Direção e tamanho | maior | `<#>` (devolve com sinal trocado) |
| Euclidiana | Distância em linha reta | **menor** | `<->` |

Com vetores normalizados (tamanho 1), as três dão a **mesma ordem**. O modelo local daqui devolve vetores de tamanho perto de 4,5, por isso normalizamos.

**Parecido não é igual a "certo".** Medido com o modelo deste módulo, contra "Quero cancelar minha assinatura":

| Cosseno | Frase |
|---|---|
| 0,81 | **Não** quero cancelar minha assinatura |
| 0,74 | I want to cancel my subscription |
| 0,47 | Como faço para encerrar meu plano? |

A frase de sentido oposto ganhou: embeddings captam bem o assunto e mal a negação. O módulo 5 ataca isso com reranking.

**Índices aproximados.** A busca exata compara a consulta com todos os vetores. Índices olham só uma parte, trocando um pouco de acerto (recall) por velocidade:

| | IVFFlat | HNSW |
|---|---|---|
| Ideia | Divide os vetores em grupos e olha só os mais próximos | Grafo de vizinhos, navegado do geral para o detalhe |
| Criar | Rápido | Mais lento e usa mais memória |
| Tabela vazia | Ruim: precisa dos dados antes, para formar os grupos | Funciona |
| Ajuste na busca | `ivfflat.probes` | `hnsw.ef_search` |

## O que foi feito

| Arquivo | Papel |
|---|---|
| [similaridade.py](src/busca/similaridade.py) | Cosseno, produto escalar e euclidiana |
| [embedders.py](src/busca/embedders.py) | O modelo local e o da OpenAI, com a mesma interface |
| [memoria.py](src/busca/memoria.py) | Busca exata com numpy |
| [banco.py](src/busca/banco.py) | pgvector: tabela, inserção em lote, busca e índices HNSW e IVFFlat |

Por que assim:

- **Busca em memória antes do banco.** Para poucos milhares de textos ela basta. O banco entra quando você precisa de persistência, volume ou filtros.
- **pgvector como principal.** Os vetores ficam junto dos dados, no Postgres: mesmo backup, mesmas transações, `JOIN` e `WHERE` normais.
- **Uma tabela por modelo.** Comparar vetores de modelos diferentes não dá erro, só resultado sem sentido.
- **Modelo local por padrão.** É grátis e funciona em português. Para textos longos ele não serve bem: lê só os primeiros 128 tokens.

## Como rodar

```bash
cd modulo-03-embeddings
uv sync
docker compose up -d --wait    # com o Docker Desktop aberto
uv run pytest                  # sem Docker, os testes do banco são pulados
```

```bash
uv run busca buscar "quanto posso gastar com comida viajando?"
uv run busca indexar
uv run busca buscar "esqueci meu login" --onde pgvector
```

Na primeira vez, baixa o modelo (cerca de 220 MB) para a pasta `.cache/` na raiz do projeto, dividida com os próximos módulos.

```bash
uv run python experimentos/1_similaridade.py
uv run python experimentos/2_indices.py                      # precisa do Docker
uv run --group bancos python experimentos/3_outros_bancos.py
```

Para usar a OpenAI, acrescente `--env-file ../.env` ao `uv run` e `--modelo openai` ao comando. O preço é US$ 0,02 por milhão de tokens.

Para desligar o banco: `docker compose down`. Com `-v`, apaga também os dados.

## pgvector, Qdrant e Chroma

| | pgvector | Qdrant | Chroma |
|---|---|---|---|
| O que é | Extensão do Postgres | Banco só de vetores | Banco leve, dentro do processo ou servidor |
| Consulta | SQL | API própria | API própria |
| Dados extras | Colunas e `JOIN` | Payload em JSON | Metadados |
| Escolha quando | Você já usa Postgres | Vetores são o centro do sistema, com muito volume ou filtros | Quer prototipar rápido |

O experimento 3 mostra que os três devolvem os mesmos textos: quem define a qualidade é o **modelo de embedding**. O banco define operação e velocidade.

## Para revisar

Tudo medido nesta máquina, com o modelo local.

**Existe um corte de similaridade que sirva para todas as perguntas?** Não. "Melhor receita de lasanha", que não tem resposta na base, tira no máximo 0,18, e isso parece fácil de cortar. Mas "quando não posso fazer deploy?" acerta com 0,45, e "14h" **erra** com 0,25. Subir o corte derruba acertos, baixar deixa passar lixo. Quem separa melhor é um reranker (módulo 5) ou o próprio modelo, ao ler.

**Por que "banco" sozinho busca mal?** Os três primeiros são notas fiscais (0,23), notebook (0,20) e senha (0,18). A palavra solta é ambígua, e o vetor dela fica no meio dos sentidos, perto de nenhum. Com contexto, cada sentido aparece: "qual a agenda de backup do banco de dados?" acha o certo com 0,66, e "sentar no banco da praça", com 0,26.

**"Diárias", aqui e no módulo 2?** A busca por palavras de lá não acha nada. Aqui vêm home office (0,41), férias (0,34) e backup diário (0,34): o modelo entendeu "dia", não "hospedagem". Significado também erra, só que sem avisar.

**E termos exatos?** "#plantao" dá certo (0,38). "14h" traz o texto de deploy (0,25), que não responde. Código, sigla, hora e nome próprio pedem busca por palavra. O módulo 5 junta as duas.

**Quando o índice vale a pena?**

| Vetores | Exata | IVFFlat | HNSW | Criar (IVFFlat / HNSW) |
|---|---|---|---|---|
| 1 mil | 4,1 ms, 100% | não usado pelo planejador | 90 a 100% | instantâneo |
| 30 mil | 20,2 ms, 100% | probes 1: 1,2 ms, 92%; 10: 7,4 ms, 99% | ef 10: 1,2 ms, 95%; 40: 1,4 ms, 100% | 0,3 s / 3,2 s |
| 100 mil | 22,7 ms, 100% | probes 1: 1,4 ms, 100% | ef 10: 1,6 ms, 74%; 40: 1,7 ms, 95%; 200: 2,6 ms, 100% | 1,1 s / 28,5 s |

A porcentagem é o recall@10, com vetores sintéticos de 128 dimensões. Três leituras:

- Com mil vetores, o índice não compensa: a busca exata já leva 4 ms.
- `probes` e `ef_search` são o botão entre tempo e recall. O valor certo muda com o tamanho da base: `ef_search=10` caiu de 95% para 74% de 30 para 100 mil vetores. Um índice bom hoje piora calado quando a base cresce, então meça o recall de tempos em tempos.
- O HNSW levou 26 vezes mais para ser criado com 100 mil. Os tempos variam de uma rodada para outra; dados reais são mais difíceis que estes.

**E se o índice usar `vector_l2_ops`?** Nada quebra à vista. A busca ordena por `<=>` (cosseno), o índice só serve para `<->` (euclidiana), e o Postgres volta a varrer a tabela inteira. Os resultados continuam certos, e a consulta fica lenta em produção. Por isso há um teste que lê o `EXPLAIN` e confere que o índice foi usado.

## Ideias para guardar

- **Trocar o modelo de embedding obriga a refazer todos os vetores.** Vetores de modelos diferentes não se comparam, mesmo com o mesmo número de dimensões. Daí uma tabela por modelo: dá para montar a nova enquanto a antiga atende.
- **Recall de 95% serve para "produtos parecidos"**, onde ninguém nota um que faltou. Não serve para achar uma cláusula de contrato ou uma duplicata de cadastro, em que o que falta é o erro.
- **Um PDF de 50 páginas não cabe num vetor.** Este modelo lê 128 tokens e ignora o resto. Mesmo um que lesse tudo daria a média de 50 assuntos. É preciso cortar (módulo 4).
