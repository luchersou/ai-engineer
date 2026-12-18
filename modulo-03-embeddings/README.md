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

| Arquivo | Papel | Estado |
|---|---|---|
| `similaridade.py` | Cosseno e euclidiana | **TODO 1** |
| `embedders.py` | Modelo local | Pronto |
| `embedders.py` | Modelo por API (OpenAI) | **TODO 2** |
| `memoria.py` | Busca exata com numpy | **TODO 3** |
| `banco.py` | Conexão, tabela, inserção em lote | Pronto |
| `banco.py` | Busca no pgvector | **TODO 4** |
| `banco.py` | Índices HNSW e IVFFlat | **TODO 5** |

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
uv run pytest                  # vermelho = TODO; sem Docker, os testes do banco são pulados
```

Depois do TODO 3, e depois do TODO 4:

```bash
uv run busca buscar "quanto posso gastar com comida viajando?"
uv run busca indexar
uv run busca buscar "esqueci meu login" --onde pgvector
```

Na primeira vez, baixa o modelo (cerca de 220 MB) para a pasta `.cache/` na raiz do projeto, dividida com os próximos módulos.

```bash
uv run python experimentos/1_similaridade.py                 # TODO 1
uv run python experimentos/2_indices.py                      # TODOs 4 e 5
uv run --group bancos python experimentos/3_outros_bancos.py # só precisa do modelo
```

Para usar a OpenAI (TODO 2), acrescente `--env-file ../.env` ao `uv run` e `--modelo openai` ao comando. O preço é US$ 0,02 por milhão de tokens.

Para desligar o banco: `docker compose down`. Com `-v`, apaga também os dados.

## pgvector, Qdrant e Chroma

| | pgvector | Qdrant | Chroma |
|---|---|---|---|
| O que é | Extensão do Postgres | Banco só de vetores | Banco leve, dentro do processo ou servidor |
| Consulta | SQL | API própria | API própria |
| Dados extras | Colunas e `JOIN` | Payload em JSON | Metadados |
| Escolha quando | Você já usa Postgres | Vetores são o centro do sistema, com muito volume ou filtros | Quer prototipar rápido |

O experimento 3 mostra que os três devolvem os mesmos textos: quem define a qualidade é o **modelo de embedding**. O banco define operação e velocidade.

## O que testar

1. Busque "melhor receita de lasanha". A base não tem nada disso, e mesmo assim vêm 3 resultados. Como decidir que não há resposta? Existe um corte de similaridade que funcione para todas as perguntas?
2. Busque só "banco". A base tem "banco de dados" e "banco da praça", mas nenhuma das duas aparece entre as 3 primeiras. Por que uma palavra solta e ambígua dá um embedding ruim? Melhore a pergunta até achar cada uma.
3. Faça no módulo 2 e aqui a mesma busca por "diárias". Qual a diferença?
4. Busque por um termo exato, como "#plantao" ou "14h". A busca semântica vai bem? Quando a busca por palavra é melhor?
5. `1_similaridade.py`: troque as frases por outras suas. Tente enganar o modelo.
6. `2_indices.py`: o que acontece com tempo e recall ao subir `probes` e `ef_search`? Rode também com 1000 e 100000 vetores. Com quantos o índice passa a valer a pena?
7. Troque `vector_cosine_ops` por `vector_l2_ops` no TODO 5. Que teste quebra? O que teria acontecido em produção, sem ele?

Nesta máquina, com 30 mil vetores sintéticos de 128 dimensões, o experimento 2 deu:

| Busca | Consulta | Recall@10 |
|---|---|---|
| Exata | 12,5 ms | 100% |
| IVFFlat, `probes=1` | 1,0 ms | 93% |
| IVFFlat, `probes=10` | 4,0 ms | 99% |
| HNSW, `ef_search=10` | 1,3 ms | 98% |
| HNSW, `ef_search=40` (padrão) | 1,4 ms | 100% |

Seus números vão variar, e dados reais costumam ser mais difíceis que estes.

## Perguntas para fechar

- Se você trocar o modelo de embedding, o que precisa refazer na base?
- Por que um recall de 95% pode ser aceitável em uma busca e inaceitável em outra?
- Um PDF de 50 páginas vira um embedding só? O que se perde? (É o assunto do módulo 4.)
