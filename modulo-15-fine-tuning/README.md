# Módulo 15: Fine-tuning

Até aqui, os modelos foram usados como vieram. Este módulo treina um deles: o **embedder do módulo 6** (`paraphrase-multilingual-MiniLM-L12-v2`), com perguntas sobre os documentos da Rota Norte. São dois jeitos, **fine-tune completo** e **LoRA**, comparados com o modelo base no golden do módulo 7.

**Tudo roda em CPU, de graça, em poucos minutos.** Treinar um LLM não cabe nesta máquina. Por isso a parte de LLM (dataset de instrução, máscara da perda, QLoRA) é feita até o ponto em que precisaria de GPU, e o resto fica no README.

```
uv run ajuste comparar          (2 épocas, 68 perguntas de treino, CPU)

                          base   completo      lora
teste  recall@4          0,722      0,701     0,722
teste  mrr               0,576      0,592     0,574
  contrato mrr           0,472      0,576     0,556
  ligacao  mrr           0,439      0,320     0,371
treino recall@4          0,941      1,000     1,000
treino mrr               0,792      0,939     0,887

parâmetros treinados         -  117,6 mi     147 mil (0,13%)
tempo de treino              -     108 s       77 s
tamanho salvo                -  487,7 MB     0,6 MB
```

O resultado honesto: **o fine-tune aprendeu o treino e quase não mudou o teste.** Ele melhorou o que o treino cobria (qual contrato é de qual cliente) e piorou o que não cobria (perguntas que ligam dois documentos). Com 68 perguntas, é o esperado, e entender o porquê é o objetivo do módulo.

## Conceito

### Prompt, RAG ou fine-tune?

| O problema | Resolva com | Por quê |
|---|---|---|
| O modelo não segue o formato, o tom, as regras | **prompt** (módulos 0 e 1) | grátis, muda em segundos, dá para testar no mesmo dia |
| O modelo não sabe um fato (da empresa, recente) | **RAG** (módulos 4 a 6) | o fato muda e o índice acompanha; a resposta cita a fonte |
| A busca não acha o trecho certo, porque o vocabulário é do domínio | **fine-tune do embedder ou do reranker** (este módulo) | barato, pequeno, e o RAG continua igual |
| O prompt ficou enorme de tantos exemplos, ou precisa de um modelo menor e mais barato fazendo uma tarefa estreita | **fine-tune do LLM** (LoRA) | o comportamento vai para os pesos e sai do prompt |
| O modelo não sabe um fato, e você quer pôr o fato nos pesos | quase nunca fine-tune | ele aprende o estilo da resposta muito antes do fato, inventa com confiança e não cita fonte |

A ordem de tentativa é essa: prompt, depois RAG, depois fine-tune. Cada passo custa mais para fazer e para manter (um modelo treinado precisa ser treinado de novo quando a base muda). E o fine-tune só vem depois de um eval (módulo 7): sem um número antes, não dá para saber se ele ajudou.

### O que muda quando se treina um embedder

O embedder transforma texto em vetor. Treinar é mexer nos pesos para que a pergunta fique **perto** do trecho que a responde e **longe** dos outros. O dado de treino é uma lista de pares (pergunta, trecho certo), e, de preferência, um trecho quase certo que não responde (o *hard negative*):

```
consulta:  "Com quanto tempo de aviso a Farmácias Vida pode encerrar o contrato?"
positivo:  "Contrato 2024-017 > 5. Rescisão  Qualquer uma das partes pode encerrar ... 90 dias"
negativo:  "Contrato 2024-022 > 5. Rescisão  Qualquer uma das partes pode encerrar ... 60 dias"
```

O negativo é o mesmo texto, de outro contrato. O modelo base não tem como separar os dois, porque o trecho não diz o nome do cliente: só o título ("Contrato 2024-017") diz, e quem sabe que o 2024-017 é da Farmácias Vida é o trecho "1. Partes". O treino põe essa ligação nos pesos. Por isso o MRR de `contrato` subiu de 0,47 para 0,58 no completo e 0,56 no LoRA.

**A perda.** A *Multiple Negatives Ranking Loss* trata cada linha do lote como uma classificação: "das 32 respostas deste lote, qual é a minha?". O positivo de uma pergunta é negativo para todas as outras, então um lote de 16 dá 31 negativos por pergunta sem rotular nada a mais.

```python
notas = normalizar(consultas) @ normalizar(positivos + negativos).T * 20   # (16, 32)
perda = cross_entropy(notas, alvo=[0, 1, 2, ..., 15])                       # a diagonal
```

### LoRA e QLoRA

No fine-tune completo, os 117 milhões de pesos mudam, e o resultado é um modelo novo de 488 MB. No LoRA, os pesos originais ficam congelados, e cada camada escolhida ganha uma correção de posto baixo:

```
W' = W + (alpha / r) · B · A        W: 384 x 384 (147 mil pesos, congelado)
                                    A: 8 x 384, B: 384 x 8 (6 mil pesos, treinados)
```

`B` começa em zero, então no passo 0 o modelo é igual ao base. O que se salva é só `A` e `B`: **0,6 MB**. Dá para ter um adaptador por cliente, ou por tarefa, em cima do mesmo modelo base, e trocar em tempo de execução. Ou fundir (`W + B·A`) e ficar com um modelo comum, do mesmo tamanho e velocidade do original.

Aqui, o LoRA treinou 0,13% dos parâmetros e ficou **no mesmo nível** do completo no teste: a diferença entre os dois é menor que a variação entre sementes (veja abaixo). Com poucos dados, treinar menos pesos também regulariza: o modelo tem menos liberdade para decorar, e o MRR de treino fica menor (0,887 contra 0,939). O tempo não caiu na mesma proporção (77 s contra 108 s), porque o custo do passo é calcular as ativações do modelo inteiro, ida e volta, e isso o LoRA não evita. Num LLM, a economia que importa é de **memória**: o otimizador Adam guarda dois números por peso treinado, e com LoRA são dois números por peso de `A` e `B`.

**QLoRA** é o LoRA com o modelo base guardado em 4 bits. Um LLM de 8 bilhões de parâmetros ocupa 16 GB em 16 bits, e cerca de 5 GB em 4 bits: cabe numa GPU de 16 GB (a T4 do Colab grátis), com os adaptadores treinados em 16 bits por cima. A quantização precisa de GPU (`bitsandbytes`), por isso não está no código.

O LoRA à mão (este módulo) e com a biblioteca `peft`, que é o que se usa na prática:

```python
# À mão (lora.py)                                  # peft
aplicar_lora(modelo, alvos=("query", "value"),     from peft import LoraConfig, get_peft_model
             r=8, alpha=16)                        config = LoraConfig(r=8, lora_alpha=16,
                                                       target_modules=["query", "value"])
                                                   modelo = get_peft_model(modelo, config)
pesos_do_adaptador(modelo)   # salvar              modelo.save_pretrained("adaptador/")
fundir_tudo(modelo)          # fundir              modelo = modelo.merge_and_unload()
```

No sentence-transformers, `modelo.add_adapter(config)` faz o mesmo sem sair da classe.

### Dataset de instrução e a máscara da perda

Para um LLM, o dado de treino é a conversa inteira, no formato de chat (`uv run ajuste instrucoes` gera 136 exemplos em JSONL):

```json
{"messages": [
  {"role": "system", "content": "Responda em uma frase, só com base na fonte. ..."},
  {"role": "user", "content": "<fonte>\nContrato 2024-022 > 5. Rescisão\n...60 dias...\n</fonte>\n\nPergunta: Com quanto tempo de aviso a Farmácias Vida pode encerrar o contrato?"},
  {"role": "assistant", "content": "Não encontrei isso nos documentos."}
]}
```

Três decisões de dataset que mais pesam:

- **Exemplos negativos.** Metade dos exemplos tem a fonte errada (o hard negative de `montar_pares`) e a resposta "Não encontrei". Sem eles, o modelo aprende que a fonte sempre responde, e inventa quando não responde. O exemplo acima é o mais traiçoeiro: o trecho parece certo, mas é do contrato de outro cliente.
- **Perda só na resposta.** O modelo prevê todos os tokens, mas só os do assistente contam na perda; o resto recebe `-100`. Neste dataset, **90% dos tokens são prompt** (system, fonte e pergunta). Sem máscara, 90% do sinal ensinaria o modelo a escrever trechos de documento.
- **O mesmo chat template no treino e no uso.** Cada família de modelo marca os papéis de um jeito (`<|im_start|>`, `<|start_header_id|>`...). Usar `tokenizer.apply_chat_template` do próprio modelo, sempre.

O treino de um LLM com esse arquivo, para rodar no Colab com GPU (não roda aqui):

```python
from datasets import load_dataset
from peft import LoraConfig
from trl import SFTConfig, SFTTrainer

dados = load_dataset("json", data_files="estado/instrucoes.jsonl")["train"]
treinador = SFTTrainer(
    model="Qwen/Qwen3-0.6B",                       # pequeno, multilíngue, cabe na T4
    train_dataset=dados,
    peft_config=LoraConfig(r=16, lora_alpha=32, target_modules="all-linear"),
    args=SFTConfig(output_dir="saida", num_train_epochs=2, assistant_only_loss=True),
)
treinador.train()
```

`assistant_only_loss=True` faz o mesmo que `mascara_de_perda`. Ela só funciona se o chat template do modelo marca onde começa e termina a resposta (`{% generation %}`); nem todos marcam, e o `trl` avisa quando não dá.

### O laço de treino à mão, e com o Trainer

```python
# treino.py                                        # sentence-transformers
for epoca in range(epocas):                        from sentence_transformers import (
    for lote in lotes(pares, 16, rng):                 SentenceTransformerTrainer, losses)
        perda = perda_contrastiva(                 treinador = SentenceTransformerTrainer(
            codificar(consultas),                      model=modelo,
            codificar(positivos),                      train_dataset=Dataset.from_list(pares),
            codificar(negativos))                      loss=losses.MultipleNegativesRankingLoss(modelo),
        otimizador.zero_grad()                     )
        perda.backward()                           treinador.train()
        otimizador.step()
```

O `Trainer` acrescenta o que um treino de verdade precisa: aquecimento e decaimento da taxa de aprendizado, avaliação a cada N passos, checkpoints, precisão mista, várias GPUs. O laço à mão mostra o que sobra quando se tira isso tudo: são cinco linhas.

## O que foi feito

```
src/ajuste/
  corpus.py       trechos do módulo 5, treino (dados/treino.json) e teste (golden do módulo 7)
  dados.py        pares com hard negative e checagem de vazamento
  treino.py       perda contrastiva, lotes sem positivo repetido, laço de treino
  lora.py         LoRALinear, aplicar_lora, salvar e fundir
  avaliar.py      recall@4 e MRR só com o embedder
  instrucoes.py   dataset de SFT em JSONL e máscara da perda
  cli.py          ajuste vazamento | base | treinar [--lora] | comparar | instrucoes
dados/treino.json  68 perguntas escritas à mão, com resposta e evidência
```

Leia na ordem `corpus.py`, `dados.py`, `treino.py`, `lora.py`. O `instrucoes.py` é independente.

Decisões:

- **O embedder, não o reranker.** O plano dizia "embedding ou reranker". O embedder do módulo 6 tem um problema medido (no módulo 14, "ramal do suporte" deu 0,22 com o trecho certo), é pequeno (117 mi) e treina em CPU. O reranker (`bge-reranker-v2-m3`, 568 mi) levaria cinco vezes mais. A técnica é a mesma, com outra perda (o reranker recebe o par e dá uma nota; `CrossEncoderTrainer` com `BinaryCrossEntropyLoss`).
- **Busca só com o embedder.** Sem BM25 e sem reranker, para medir só o que mudou. Com a busca híbrida do módulo 5, parte do ganho e da perda ficaria escondida.
- **Teste = golden do módulo 7**, sem as perguntas de imagem (os trechos do módulo 5 não têm as descrições), sem as de "sem resposta" e sem as de tabela (a linha da tabela cai num trecho sem o cabeçalho: dá zero com qualquer embedder, e fine-tune não conserta chunking). Sobram 24.
- **Treino escrito à mão.** 68 perguntas, uma ou duas por seção, com outras palavras e outros fatos que as do golden. O jeito comum é gerar com um LLM (uma pergunta por trecho, várias versões); aqui seria pago, e um dataset escrito à mão é mais fácil de conferir.
- **Laço próprio, sem `datasets` nem `accelerate`.** Menos dependências e dá para ler. `torch` vem do índice de CPU do PyTorch: a roda com CUDA tem vários GB e esta máquina não tem GPU.
- **A semente vem antes do sorteio de `A`.** `aplicar_lora` chama `torch.manual_seed` antes de criar as matrizes. Semear só no laço de treino deixaria cada execução começar de um ponto diferente, e o número do README não se repetiria. `--semente` troca o ponto de partida, para medir a variação.
- **Taxas diferentes:** 2e-5 no completo (os pesos já são bons; passo grande estraga) e 1e-3 no LoRA (`B` começa em zero e precisa andar).

### O que a medição mostrou

| Épocas | completo: teste recall@4 / MRR | LoRA: teste recall@4 / MRR | treino MRR (completo / LoRA) |
|---|---|---|---|
| 0 (base) | 0,722 / 0,576 | 0,722 / 0,576 | 0,792 |
| 1 | 0,722 / 0,577 | 0,722 / 0,575 | 0,909 / 0,849 |
| **2 (padrão)** | 0,701 / 0,592 | 0,722 / 0,574 | 0,939 / 0,887 |
| 4 | 0,660 / 0,576 | 0,681 / 0,578 | 0,956 / 0,934 |
| 8 | não medido | 0,660 / 0,569 | não medido / 0,961 |

- **O treino sobe sempre; no teste, o MRR fica parado e o recall cai a partir da quarta época.** É overfitting, e só aparece porque há um conjunto de teste separado. Medindo só no treino, 4 épocas pareceria a melhor escolha.
- **O completo decora mais rápido.** Com 117 milhões de pesos livres, o MRR de treino sobe antes, e o recall do teste já cai na segunda época.
- **O MRR geral do LoRA é ruído.** Com cinco sementes: 0,574, 0,575, 0,589, 0,581 e 0,601. A faixa cobre o base (0,576) e o completo (0,592), então não dá para dizer que um é melhor. Os efeitos por tipo se repetem nas cinco: `contrato` sobe (0,556 a 0,639) e `ligacao` cai (0,348 a 0,375).
- **Ganhou onde o treino ensinou:** `contrato` (MRR 0,47 → 0,56 no LoRA). `secao` também subiu (0,85 → 0,90), mas são poucas perguntas.
- **Perdeu onde o treino não ensinou:** `ligacao` (0,44 → 0,37). Perguntas como "quem lidera a equipe do sistema que emite o RN-5204?" precisam de dois trechos; o fine-tune deixou o modelo mais confiante em um só. Para essas, a resposta é o grafo do módulo 6, não pesos.
- **Uma pergunta caiu por causa de outra.** `simples-4` ("Apaguei um arquivo sem querer, tem volta?") perdeu o primeiro lugar e caiu para o segundo, nos dois modelos treinados. O trecho certo, "E-mail e arquivos", aparece no treino com outra pergunta ("tamanho máximo de anexo"), e o modelo aprendeu a ligar esse trecho a anexos. Um trecho que fala de duas coisas precisa de perguntas sobre as duas.
- **24 perguntas são poucas.** Uma pergunta a mais ou a menos no top 4 muda o recall em 0,04. As diferenças de MRR geral acima estão nesse ruído. O teste pareado do módulo 7 (`comparar_pareado`) é a ferramenta para dizer se a diferença é real.

## Como rodar

```bash
cd modulo-15-fine-tuning
uv sync                         # torch para CPU, ~200 MB
uv run pytest

uv run ajuste base              # baixa o modelo (~470 MB, uma vez, em ../.cache) e mede
uv run ajuste vazamento         # treino parecido demais com o teste?
uv run ajuste treinar           # ~2 min, salva em estado/modelo-completo
uv run ajuste treinar --lora    # ~1,5 min, salva estado/adaptador-lora.pt
uv run ajuste comparar          # a tabela do começo, e o primeiro trecho achado quando mudou
uv run ajuste instrucoes        # estado/instrucoes.jsonl

uv run ajuste treinar --lora --epocas 4 --r 16 --taxa 5e-4    # mais épocas, posto maior
uv run ajuste treinar --lora --semente 1                      # quanto o resultado varia?
uv run ajuste treinar --lora --sem-negativos                  # só os negativos do próprio lote
```

No Windows, o `huggingface_hub` avisa que não consegue criar links simbólicos no cache. É só aviso: ele copia os arquivos em vez de ligar, e ocupa um pouco mais de disco.

## Para revisar

Perguntas já respondidas. Os números são do LoRA com 2 épocas, salvo quando a resposta diz outra coisa.

**1. Quantas épocas?** Poucas. De 1 para 8 épocas, o MRR de treino vai de 0,849 a 0,961, e o recall de teste cai de 0,722 para 0,660. O MRR de `ligacao` cai a cada passo: 0,425, 0,371, 0,317, 0,290. Escolher as épocas olhando o teste também contamina o teste: num projeto com mais dados, a escolha usaria um terceiro conjunto, de validação.

**2. O hard negative ajudou?** Não dá para afirmar. Com três sementes, o MRR de teste foi 0,574, 0,575 e 0,589 com ele, e 0,602, 0,582 e 0,582 sem ele. A perda sem negativos é bem menor (0,26 → 0,19, contra 0,59 → 0,56), mas isso só diz que a tarefa ficou mais fácil: perdas de tarefas diferentes não se comparam. Sem eles o treino leva metade do tempo (38 s contra 77 s).

**3. O que muda com o posto `r`?** A capacidade de decorar.

| r | Parâmetros | Teste recall@4 / MRR | Treino MRR |
|---|---|---|---|
| 2 | 36.864 | 0,722 / 0,560 | 0,814 |
| **8 (padrão)** | 147.456 | 0,722 / 0,574 | 0,887 |
| 32 | 589.824 | 0,681 / 0,618 | 0,944 |

O treino sobe com `r`. No teste, `r=32` ganha MRR e perde recall. É uma semente só, então não serve para escolher o `r`.

**4. O que acontece se o teste vazar para o treino?** O número sobe sem o modelo melhorar. Com três perguntas do golden copiadas para o treino com uma palavra trocada, o MRR de teste foi de 0,574 para 0,637. `ajuste vazamento` pega as três (semelhança de 0,67, 0,60 e 0,50). A checagem compara palavras: uma paráfrase com outras palavras passa. Também passa, e aqui é de propósito, o mesmo **trecho** aparecer no treino com outra pergunta: o corpus é pequeno, e separar por trecho deixaria treino de menos. Por isso o teste mede perguntas novas sobre documentos conhecidos, não documentos novos.

**5. Como consertar o `simples-4`?** Com dado, não com hiperparâmetro. Duas perguntas novas sobre arquivos apagados levaram o trecho certo de volta ao primeiro lugar, e o MRR de teste foi a 0,637. Mas as perguntas foram escritas depois de ver o erro no teste, o que é uma forma de vazamento que a checagem não pega. Por isso elas não entraram em `dados/treino.json`.

**6. O ganho chega ao RAG?** Não. O modelo completo no lugar do embedder no RAG do módulo 5, medido com o golden do módulo 7:

| Busca | base: recall@4 / MRR | treinado: recall@4 / MRR |
|---|---|---|
| só embedder | 0,54 / 0,42 | 0,53 / 0,43 |
| + BM25 | 0,59 / 0,52 | 0,59 / 0,53 |
| + reranker | 0,62 / 0,55 | 0,62 / 0,55 |

BM25 e reranker já corrigem o que o treino corrigiria. Com este volume de dados, o modelo treinado não iria para produção: não paga o custo de treinar de novo e reindexar.

**7. O que não foi medido?** O treino do LLM com `instrucoes.jsonl` (o trecho do `SFTTrainer`) e o QLoRA: precisam de GPU. O arquivo e a máscara são testados aqui; o treino em si, não.
