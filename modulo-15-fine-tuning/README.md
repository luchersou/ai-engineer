# Módulo 15: Fine-tuning

Até aqui, os modelos foram usados como vieram. Este módulo treina um deles: o **embedder do módulo 6** (`paraphrase-multilingual-MiniLM-L12-v2`), com perguntas sobre os documentos da Rota Norte. São dois jeitos, **fine-tune completo** e **LoRA**, comparados com o modelo base no golden do módulo 7.

**Tudo roda em CPU, de graça, em poucos minutos.** Treinar um LLM não cabe nesta máquina. Por isso a parte de LLM (dataset de instrução, máscara da perda, QLoRA) é feita até o ponto em que precisaria de GPU, e o resto fica no README.

```
uv run ajuste comparar          (2 épocas, 68 perguntas de treino, CPU)

                          base   completo      lora
teste  recall@4          0,722      0,701     0,722
teste  mrr               0,576      0,592     0,593
  contrato mrr           0,472      0,576     0,639
  ligacao  mrr           0,439      0,320     0,368
treino recall@4          0,941      1,000     1,000
treino mrr               0,792      0,939     0,885

parâmetros treinados         -  117,6 mi     147 mil (0,13%)
tempo de treino              -     108 s       73 s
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

O negativo é o mesmo texto, de outro contrato. O modelo base não tem como separar os dois, porque o trecho não diz o nome do cliente: só o título ("Contrato 2024-017") diz, e quem sabe que o 2024-017 é da Farmácias Vida é o trecho "1. Partes". O treino põe essa ligação nos pesos. Por isso o MRR de `contrato` subiu de 0,47 para 0,64.

**A perda (TODO 3).** A *Multiple Negatives Ranking Loss* trata cada linha do lote como uma classificação: "das 32 respostas deste lote, qual é a minha?". O positivo de uma pergunta é negativo para todas as outras, então um lote de 16 dá 31 negativos por pergunta sem rotular nada a mais.

```python
notas = normalizar(consultas) @ normalizar(positivos + negativos).T * 20   # (16, 32)
perda = cross_entropy(notas, alvo=[0, 1, 2, ..., 15])                       # a diagonal
```

### LoRA e QLoRA (TODOs 4 e 5)

No fine-tune completo, os 117 milhões de pesos mudam, e o resultado é um modelo novo de 488 MB. No LoRA, os pesos originais ficam congelados, e cada camada escolhida ganha uma correção de posto baixo:

```
W' = W + (alpha / r) · B · A        W: 384 x 384 (147 mil pesos, congelado)
                                    A: 8 x 384, B: 384 x 8 (6 mil pesos, treinados)
```

`B` começa em zero, então no passo 0 o modelo é igual ao base. O que se salva é só `A` e `B`: **0,6 MB**. Dá para ter um adaptador por cliente, ou por tarefa, em cima do mesmo modelo base, e trocar em tempo de execução. Ou fundir (`W + B·A`) e ficar com um modelo comum, do mesmo tamanho e velocidade do original.

Aqui, o LoRA treinou 0,13% dos parâmetros e ficou **melhor** que o completo no teste. Com poucos dados, treinar menos pesos é uma forma de regularização: o modelo tem menos liberdade para decorar o treino e esquecer o resto. O tempo não caiu na mesma proporção (73 s contra 108 s), porque o custo do passo é calcular as ativações do modelo inteiro, ida e volta, e isso o LoRA não evita. Num LLM, a economia que importa é de **memória**: o otimizador Adam guarda dois números por peso treinado, e com LoRA são dois números por peso de `A` e `B`.

**QLoRA** é o LoRA com o modelo base guardado em 4 bits. Um LLM de 8 bilhões de parâmetros ocupa 16 GB em 16 bits, e cerca de 5 GB em 4 bits: cabe numa GPU de 16 GB (a T4 do Colab grátis), com os adaptadores treinados em 16 bits por cima. A quantização precisa de GPU (`bitsandbytes`), por isso não está no código.

O LoRA à mão (este módulo) e com a biblioteca `peft`, que é o que se usa na prática:

```python
# À mão (TODOs 4 e 5)                              # peft
aplicar_lora(modelo, alvos=("query", "value"),     from peft import LoraConfig, get_peft_model
             r=8, alpha=16)                        config = LoraConfig(r=8, lora_alpha=16,
                                                       target_modules=["query", "value"])
                                                   modelo = get_peft_model(modelo, config)
pesos_do_adaptador(modelo)   # salvar              modelo.save_pretrained("adaptador/")
fundir_tudo(modelo)          # fundir              modelo = modelo.merge_and_unload()
```

No sentence-transformers, `modelo.add_adapter(config)` faz o mesmo sem sair da classe.

### Dataset de instrução e a máscara da perda (TODO 6)

Para um LLM, o dado de treino é a conversa inteira, no formato de chat (`uv run ajuste instrucoes` gera 136 exemplos em JSONL):

```json
{"messages": [
  {"role": "system", "content": "Responda em uma frase, só com base na fonte. ..."},
  {"role": "user", "content": "<fonte>\nContrato 2024-022 > 5. Rescisão\n...60 dias...\n</fonte>\n\nPergunta: Com quanto tempo de aviso a Farmácias Vida pode encerrar o contrato?"},
  {"role": "assistant", "content": "Não encontrei isso nos documentos."}
]}
```

Três decisões de dataset que mais pesam:

- **Exemplos negativos.** Metade dos exemplos tem a fonte errada (o hard negative do TODO 1) e a resposta "Não encontrei". Sem eles, o modelo aprende que a fonte sempre responde, e inventa quando não responde. O exemplo acima é o mais traiçoeiro: o trecho parece certo, mas é do contrato de outro cliente.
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

`assistant_only_loss=True` é a máscara do TODO 6. Ela só funciona se o chat template do modelo marca onde começa e termina a resposta (`{% generation %}`); nem todos marcam, e o `trl` avisa quando não dá.

### O laço de treino à mão, e com o Trainer

```python
# treino.py (PRONTO)                               # sentence-transformers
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
  dados.py        pares com hard negative (TODO 1) e checagem de vazamento (TODO 2)
  treino.py       perda contrastiva (TODO 3), lotes sem positivo repetido, laço de treino
  lora.py         LoRALinear (TODO 4), aplicar_lora (TODO 5), salvar e fundir
  avaliar.py      recall@4 e MRR só com o embedder
  instrucoes.py   dataset de SFT em JSONL e máscara da perda (TODO 6)
  cli.py          ajuste vazamento | base | treinar [--lora] | comparar | instrucoes
dados/treino.json  68 perguntas escritas à mão, com resposta e evidência
```

| TODO | Arquivo | O que fazer | Testes |
|---|---|---|---|
| 1 | [dados.py](src/ajuste/dados.py) | `montar_pares`: o único trecho com a evidência e o hard negative pelo BM25 | [test_1_pares.py](tests/test_1_pares.py) |
| 2 | [dados.py](src/ajuste/dados.py) | `checar_vazamento`: Jaccard entre perguntas de treino e de teste | [test_2_vazamento.py](tests/test_2_vazamento.py) |
| 3 | [treino.py](src/ajuste/treino.py) | `perda_contrastiva`: negativos do lote, escala, cross-entropy | [test_3_perda.py](tests/test_3_perda.py) |
| 4 | [lora.py](src/ajuste/lora.py) | `LoRALinear.forward` e `fundir` | [test_4_lora_camada.py](tests/test_4_lora_camada.py) |
| 5 | [lora.py](src/ajuste/lora.py) | `aplicar_lora`: congelar, achar as camadas pelo nome, trocar | [test_5_aplicar_lora.py](tests/test_5_aplicar_lora.py) |
| 6 | [instrucoes.py](src/ajuste/instrucoes.py) | `mascara_de_perda`: rótulo `-100` em tudo que não é resposta | [test_6_mascara.py](tests/test_6_mascara.py) |

Dependências: dois testes do TODO 5 usam o 4 (a saída da camada e a fusão). `uv run ajuste treinar` precisa do 1, do 2 e do 3; com `--lora`, também do 4 e do 5. `uv run ajuste instrucoes` precisa do 1 e do 6.

Decisões:

- **O embedder, não o reranker.** O plano dizia "embedding ou reranker". O embedder do módulo 6 tem um problema medido (no módulo 14, "ramal do suporte" deu 0,22 com o trecho certo), é pequeno (117 mi) e treina em CPU. O reranker (`bge-reranker-v2-m3`, 568 mi) levaria cinco vezes mais. A técnica é a mesma, com outra perda (o reranker recebe o par e dá uma nota; `CrossEncoderTrainer` com `BinaryCrossEntropyLoss`).
- **Busca só com o embedder.** Sem BM25 e sem reranker, para medir só o que mudou. Com a busca híbrida do módulo 5, parte do ganho e da perda ficaria escondida.
- **Teste = golden do módulo 7**, sem as perguntas de imagem (os trechos do módulo 5 não têm as descrições), sem as de "sem resposta" e sem as de tabela (a linha da tabela cai num trecho sem o cabeçalho: dá zero com qualquer embedder, e fine-tune não conserta chunking). Sobram 24.
- **Treino escrito à mão.** 68 perguntas, uma ou duas por seção, com outras palavras e outros fatos que as do golden. O jeito comum é gerar com um LLM (uma pergunta por trecho, várias versões); aqui seria pago, e um dataset escrito à mão é mais fácil de conferir.
- **Laço próprio, sem `datasets` nem `accelerate`.** Menos dependências e dá para ler. `torch` vem do índice de CPU do PyTorch: a roda com CUDA tem vários GB e esta máquina não tem GPU.
- **Taxas diferentes:** 2e-5 no completo (os pesos já são bons; passo grande estraga) e 1e-3 no LoRA (`B` começa em zero e precisa andar).

### O que a medição mostrou

| Épocas | completo: teste recall@4 / MRR | LoRA: teste recall@4 / MRR | treino MRR (completo / LoRA) |
|---|---|---|---|
| 0 (base) | 0,722 / 0,576 | 0,722 / 0,576 | 0,792 |
| 1 | 0,722 / 0,577 | 0,722 / 0,575 | 0,909 / 0,854 |
| **2 (padrão)** | 0,701 / 0,592 | **0,722 / 0,593** | 0,939 / 0,885 |
| 4 | 0,660 / 0,576 | 0,681 / 0,576 | 0,956 / 0,934 |

- **O treino sobe sempre; o teste para de subir na segunda época e cai na quarta.** É overfitting de livro, e só aparece porque há um conjunto de teste separado. Medindo só no treino, 4 épocas pareceria a melhor escolha.
- **O completo piora antes do LoRA.** Com 117 milhões de pesos livres, ele decora mais rápido.
- **Ganhou onde o treino ensinou:** `contrato` (MRR 0,47 → 0,64 no LoRA), `secao` (0,85 → 0,90).
- **Perdeu onde o treino não ensinou:** `ligacao` (0,44 → 0,37). Perguntas como "quem lidera a equipe do sistema que emite o RN-5204?" precisam de dois trechos; o fine-tune deixou o modelo mais confiante em um só. Para essas, a resposta é o grafo do módulo 6, não pesos.
- **Uma pergunta caiu por causa de outra.** `simples-4` ("Apaguei um arquivo sem querer, tem volta?") saiu do top 4. O trecho certo, "E-mail e arquivos", aparece no treino com outra pergunta ("tamanho máximo de anexo"), e o modelo aprendeu a ligar esse trecho a anexos. Um trecho que fala de duas coisas precisa de perguntas sobre as duas.
- **24 perguntas são poucas.** Uma pergunta a mais ou a menos no top 4 muda o recall em 0,04. As diferenças de MRR acima estão nesse ruído. O teste pareado do módulo 7 (TODO 5 de lá) é a ferramenta para dizer se a diferença é real.

## Como rodar

```bash
cd modulo-15-fine-tuning
uv sync                         # torch para CPU, ~200 MB
uv run pytest                   # 9 passam já; os de TODO falham até você fazer

uv run ajuste base              # baixa o modelo (~470 MB, uma vez, em ../.cache) e mede
uv run ajuste vazamento         # depois do TODO 2
uv run ajuste treinar           # depois dos TODOs 1 a 3: ~2 min, salva em estado/modelo-completo
uv run ajuste treinar --lora    # depois dos 4 e 5: ~1,5 min, salva estado/adaptador-lora.pt
uv run ajuste comparar          # a tabela do começo, e o primeiro trecho achado quando mudou
uv run ajuste instrucoes        # depois do 1 e do 6: estado/instrucoes.jsonl

uv run ajuste treinar --lora --epocas 4 --r 16 --taxa 5e-4    # para os experimentos
```

No Windows, o `huggingface_hub` avisa que não consegue criar links simbólicos no cache. É só aviso: ele copia os arquivos em vez de ligar, e ocupa um pouco mais de disco.

## O que testar

1. **Curva de épocas.** Rode `treinar --lora` com 1, 2, 4 e 8 épocas e anote treino e teste em cada uma. Em que época o teste começa a cair? Se você só tivesse o número do treino, qual escolheria?
2. **Vazamento de propósito.** Copie três perguntas do golden para `dados/treino.json` mudando uma palavra. O TODO 2 pega? Desligue a checagem no `cli.py`, treine e veja o "ganho" no teste. Esse é o número que aparece em muito artigo de blog.
3. **Sem hard negative.** No `treino.py`, passe `None` no lugar dos negativos e treine de novo. A perda cai mais rápido ou mais devagar? E o MRR de `contrato`, que depende de separar textos quase iguais?
4. **Conserte a `simples-4` sem olhar o golden.** Escreva mais perguntas de treino para os trechos que falam de mais de um assunto (E-mail e arquivos, Equipamentos). A `simples-4` volta? Alguma outra cai? (Cuidado para não escrever a própria pergunta do teste: é o experimento 2.)
5. **Posto do LoRA.** Compare `--r 2`, `--r 8` e `--r 32`: parâmetros treinados, tamanho do adaptador e teste. A partir de que `r` não muda mais nada? Tente também `alvos=("query", "key", "value", "dense")` em `aplicar_lora`.
6. **O modelo treinado no RAG.** Aponte o `Embedder` do módulo 6 para `estado/modelo-completo` (ele usa o fastembed, que lê ONNX: o caminho mais curto é trocar por `SentenceTransformer("estado/modelo-completo")` com a mesma interface) e rode o eval de busca do módulo 7 (`uv run evals busca`). Com BM25 e reranker por cima, o ganho do fine-tune aumenta, some ou vira perda?
7. **Dataset de instrução.** Abra `estado/instrucoes.jsonl` e procure exemplos negativos em que o trecho "parece" responder. Um LLM pequeno erraria qual deles? Se tiver uma conta no Colab, rode o `SFTTrainer` acima com o `Qwen3-0.6B` (GPU T4 grátis) e compare as respostas antes e depois.
