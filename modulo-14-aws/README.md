# Módulo 14: Deploy na AWS

O RAG dos módulos anteriores, agora como uma aplicação na AWS: **API Gateway → Lambda → Bedrock**, com o índice num arquivo no **S3**, e toda a infraestrutura descrita em **CDK** (Python).

**Custo zero por padrão.** Tudo roda e é testado sem conta na AWS: o Bedrock é simulado (Stubber do botocore), o S3 também (moto), e a infraestrutura é conferida no template que o CDK gera (`synth`), sem criar nada. Subir na AWS de verdade é opcional e está no fim, com as proteções para não gerar cobrança.

## Conceito

### A arquitetura, e por que esta

```
                    ┌──────────────── conta AWS ───────────────────┐
  curl / app  ──▶   │ API Gateway ──▶ Lambda (rag_aws.handler) ──▶ Bedrock (Claude, Titan)
                    │ (HTTP API,          │                        │
                    │  limite de taxa)    └──▶ S3: indice/rag.npz  │
                    │                     └──▶ CloudWatch Logs     │
                    └──────────────────────────────────────────────┘
       indexar (na sua máquina) ──▶ S3
```

| Onde rodar a API | Custo parado | Bom para | Aqui |
|---|---|---|---|
| **Lambda** | zero: cobra por requisição e milissegundo | tráfego baixo ou irregular, estudo | ✔ |
| ECS Fargate | por hora, ligado ou não (~US$ 10+/mês o menor) | tráfego constante, streaming, processos longos | só no README |
| App Runner | por hora (com pausa) | contêiner simples sem cuidar de rede | só no README |

A Lambda custa zero quando ninguém usa, e é por isso que ela serve para estudo. Os preços:

- **Cold start:** o primeiro pedido de cada container carrega o código e o índice.
- **Limite de tamanho:** 250 MB em zip. O reranker do módulo 6 não cabe, e a imagem de container (até 10 GB) caberia, com um cold start bem pior.
- **Sem streaming fácil em Python:** a Lambda transmite a resposta pela URL da função, mas o runtime gerenciado em Python não suporta. O caminho é o Lambda Web Adapter ou outro runtime. Por isso esta API devolve o JSON inteiro, como o `/perguntar` do módulo 12.

### Onde guardar os vetores

| Opção | Custo parado | Quando |
|---|---|---|
| **Arquivo no S3, busca na memória da Lambda** | centavos (armazenamento) | até dezenas de milhares de trechos: aqui são 50 |
| S3 Vectors | baixo, por uso | muitos vetores, sem servidor; também serve de base para Knowledge Bases |
| RDS Postgres + pgvector (módulo 3) | dezenas de US$/mês (instância ligada) | já tem Postgres, quer SQL junto com os vetores |
| OpenSearch Serverless | centenas de US$/mês (mínimo de capacidade) | busca híbrida grande, muitos usuários |

O plano original falava em OpenSearch ou RDS. Eles estão aqui só na tabela: qualquer um dos dois consome os créditos de uma conta de estudo em semanas, ligado ou não. O índice como arquivo é a escolha certa para este tamanho, e a interface (`Indice.buscar`) é a mesma que um banco teria por trás.

### Bedrock: três jeitos de usar

**1. Converse API.** Uma API para todos os modelos do Bedrock:

```python
# Anthropic SDK (módulos 0 a 13)                    # Bedrock Converse (aqui)
r = cliente.messages.create(                        r = bedrock.converse(
    model="claude-opus-5-5",                            modelId="anthropic.claude-opus-5-5",
    max_tokens=1500,                                    inferenceConfig={"maxTokens": 1500},
    system="regras...",                                 system=[{"text": "regras..."}],
    messages=[{"role": "user",                          messages=[{"role": "user",
               "content": "pergunta"}],                            "content": [{"text": "pergunta"}]}],
)                                                   )
r.content[0].text                                   r["output"]["message"]["content"][0]["text"]
r.usage.input_tokens                                r["usage"]["inputTokens"]
```

O Converse troca de modelo (Claude, Nova, Llama, Mistral) mudando só o `modelId`. O preço é ficar no menor denominador comum: recursos específicos do Claude chegam primeiro no SDK da Anthropic. Para usar o Claude no Bedrock com a API da Anthropic, existe o `anthropic.AnthropicBedrock()`, com o mesmo `messages.create` dos módulos anteriores. Essa é a escolha quando o código já é da Anthropic e só a conta muda para AWS.

**2. Knowledge Bases.** O RAG gerenciado. Você aponta um bucket S3 e um banco vetorial; a AWS quebra os documentos, gera os embeddings e busca:

```python
# Este módulo: você controla cada passo              # Knowledge Base: uma chamada
trechos = indice.buscar(embedder.consulta(p))        r = agente.retrieve_and_generate(
resposta = gerar(SYSTEM, montar(p, trechos))             input={"text": p},
                                                         retrieveAndGenerateConfiguration={
                                                             "type": "KNOWLEDGE_BASE",
                                                             "knowledgeBaseConfiguration": {
                                                                 "knowledgeBaseId": "KB123",
                                                                 "modelArn": ARN_DO_MODELO}})
                                                     r["output"]["text"], r["citations"]
```

A Knowledge Base economiza código e perde controle. O chunking, a busca híbrida, o reranker e a autocrítica dos módulos 5 e 6 viram opções de configuração (quando existem), e o eval do módulo 7 passa a medir uma caixa preta. Ela vale a pena quando o time não quer manter um pipeline de RAG. E o custo do banco vetorial (a tabela acima) vem junto.

**3. Agents for Bedrock.** O agente do módulo 9 gerenciado: você descreve as ferramentas (Lambdas ou esquemas OpenAPI), e a AWS roda o laço. A troca é a mesma das Knowledge Bases: menos código, menos controle sobre o laço, a aprovação humana e o estado. Não há código dele aqui.

### Menor privilégio no IAM

O módulo 13 mostrou que o modelo pode ser enganado. No IAM, a role da Lambda é a "política de ferramentas" da AWS: o que a Lambda não tem permissão de fazer, nenhuma injeção faz por ela.

```python
# Funciona, e é perigoso                                 # O mínimo (pilha.py)
funcao.add_to_role_policy(iam.PolicyStatement(           bucket.grant_read(funcao, "indice/*")
    actions=["s3:*", "bedrock:*"],                       funcao.add_to_role_policy(iam.PolicyStatement(
    resources=["*"]))                                        actions=["bedrock:InvokeModel"],
                                                             resources=[ARN_DO_CLAUDE, ARN_DO_TITAN]))
```

A versão da esquerda deixa a Lambda apagar qualquer bucket da conta e chamar o modelo mais caro do Bedrock. Os testes conferem o template gerado: só leitura, só o prefixo do índice e só os modelos configurados. Com `eco` + `palavras`, nenhuma permissão de Bedrock.

### Proteções de custo

- **Limite de taxa no API Gateway** (2 req/s, rajada de 5). Uma URL pública sem limite pode ser descoberta, e cada requisição chama o Bedrock. Acima do limite, o próprio API Gateway responde 429, sem acordar a Lambda nem cobrar por ela.
- **Orçamento com alerta por e-mail.** Ele avisa, não bloqueia: quem para o gasto é o `cdk destroy`.
- **Logs com validade** (uma semana) e **bucket que se apaga** no `destroy`. Recurso esquecido é o que gera fatura em conta de estudo.

## O que foi feito

```
src/rag_aws/        o que vai para dentro da Lambda
  bedrock.py        Converse e Titan
  indice.py         índice .npz no S3 ou no disco; carregar com cache
  rag.py            buscar → montar → gerar
  handler.py        a Lambda, com dependências montadas uma vez por container
  embedders.py      palavras (só numpy, grátis) e local (o do módulo 6)
  indexar.py        monta o índice (fora da Lambda)
  local.py          a Lambda na sua máquina, atrás de um HTTP que imita o API Gateway
infra/
  pilha.py          a pilha em CDK: S3, Lambda, API Gateway; permissões e custo
  app.py            lê as opções (-c gerador=... ) e monta a pilha
scripts/empacotar.py   monta dist/lambda com o numpy para Linux ARM, sem Docker
```

Decisões:

- **Três embedders, e o índice sabe qual o gerou.** `palavras` é grátis e roda na Lambda, mas é fraco. `local` (módulo 6) é bom e grátis, mas pesado demais para a Lambda. `titan` é bom e roda em qualquer lugar, mas cobra. Buscar com um embedder diferente do que gerou o índice devolve lixo sem erro nenhum. Por isso o handler se recusa a subir nesse caso.
- **Corte de nota baixo (0,15).** Medindo, nem o embedder semântico separa bem: "receita de lasanha" deu 0,39 com um trecho sobre equipes, e "ramal do suporte" deu 0,22 com o trecho certo. Sem o reranker, quem decide "não encontrei" é o modelo, e o corte só evita chamar o modelo para o absurdo.
- **ARM (Graviton) e 512 MB.** O ARM é cerca de 20% mais barato por GB-segundo na Lambda. O numpy precisa vir compilado para Linux ARM: o `uv` baixa a roda certa sem Docker (`scripts/empacotar.py`).
- **Erro temporário e bug têm caminhos diferentes.** Limite de taxa e instabilidade viram 503, que quem chama pode tentar de novo. `ValidationException` sobe como erro 500: é pedido malformado, e repetir não adianta.
- **A pergunta não vai para o log.** Só tamanho, tokens e tempo: pergunta de funcionário pode ter dado pessoal, e o log é lido por mais gente.
- **Configuração por variável de ambiente**, preenchida pelo CDK. O código da Lambda não sabe o nome do bucket.
- **Dependências na variável global, o resto no handler.** O que é caro (clientes do boto3, o índice) é montado no primeiro pedido do container e reaproveitado. O 404 e o 400 nem chegam a montar.

## Como rodar

### Na sua máquina (grátis)

```bash
cd modulo-14-aws
uv sync
uv run pytest

uv run indexar                # índice por palavras em estado/
uv run local                  # a Lambda em http://127.0.0.1:8014
curl -X POST localhost:8014/perguntar -d '{"pergunta": "Qual o ramal do suporte de TI?"}'
uv run local --evento         # mostra o evento que o API Gateway mandaria

# Com o embedder do módulo 6 (melhor busca, ainda grátis)
uv run indexar --embedder local
EMBEDDER=local INDICE=estado/indice-local.npz uv run local
```

No Windows, os comandos que usam o CDK (`pytest`, `synth`) terminam com um erro `ENOTEMPTY ... jsii-kernel` do Node. É a limpeza de uma pasta temporária falhando ao sair: o resultado e o código de saída não mudam.

### Gerar a infraestrutura sem criar nada (grátis)

```bash
uv run python scripts/empacotar.py                    # dist/lambda (~70 MB)
npx aws-cdk@2 synth
npx aws-cdk@2 synth -c gerador=bedrock -c embedder=titan -c email=voce@exemplo.com
```

O template sai em `cdk.out/RagModulo14.template.json`. Leia a role da Lambda e compare com `permissoes`, em [pilha.py](infra/pilha.py).

### Na AWS de verdade (opcional)

Só faça isto com uma conta no **Free plan** (contas criadas depois de 15/07/2025). Nele a AWS não cobra enquanto você não converter a conta para o plano pago, e os créditos cobrem o uso. O cadastro pede cartão. Confirme no console de Billing o plano e a validade dos créditos antes de começar.

```bash
# 0. Credenciais da AWS na máquina: aws configure (ou aws sso login)
# 1. Uma vez por conta/região: cria o bucket que o CDK usa para enviar o código
npx aws-cdk@2 bootstrap

# 2a. Sem Bedrock: só Lambda, S3 e API Gateway (eco + palavras)
uv run python scripts/empacotar.py
npx aws-cdk@2 deploy -c email=voce@exemplo.com
uv run indexar --destino s3://<Bucket da saída do deploy>/indice/rag.npz
curl -X POST <Url da saída>/perguntar -d '{"pergunta": "Qual o ramal do suporte de TI?"}'

# 2b. Com Bedrock: libere o acesso aos modelos no console do Bedrock antes
npx aws-cdk@2 deploy -c gerador=bedrock -c embedder=titan -c email=voce@exemplo.com
uv run indexar --embedder titan --destino s3://<Bucket>/indice/rag.npz

# 3. Sempre, no fim
npx aws-cdk@2 destroy
```

Cuidados:

- **ID do modelo.** O padrão é `anthropic.claude-opus-5-5`. Dependendo da região, o Bedrock só aceita o modelo por um perfil de inferência (`us.anthropic.claude-opus-5-5`). Use o ID que o console mostrar: `-c modelo=...`. A permissão do IAM se ajusta (`arns_do_modelo`).
- **Claude no Free plan.** Os modelos da Anthropic no Bedrock passam pelo AWS Marketplace, e não confirmei se o Free plan os libera. Se der `AccessDeniedException`, a API devolve 503 com a dica. Use `gerador=eco`, ou um modelo da própria Amazon (Nova) com o ID do console.
- **O `destroy` não apaga o bootstrap.** A pilha `CDKToolkit` (um bucket e um repositório ECR, quase vazios) fica. Apague pelo console do CloudFormation se não for usar mais.

## Para revisar

O servidor local foi exercitado aqui, sem AWS. Nada foi medido numa conta de verdade.

**E se a role fosse `s3:*` em `*`?** A aplicação funcionaria igual, e é por isso que ninguém percebe. Quem pega são os testes de [test_5_permissoes.py](tests/test_5_permissoes.py), que leem o template gerado: só leitura, só o prefixo `indice/`, e Bedrock só nos modelos usados.

**Quanto custa o cold start?** No `uv run local`, com o índice por palavras, a primeira pergunta levou 0,9 s e a segunda 0,2 s. A diferença é montar as dependências. Com `EMBEDDER=local` ela é bem maior, porque carrega o modelo. Na Lambda, isso acontece a cada container novo.

**E buscar com o embedder errado?** `EMBEDDER=palavras` com o índice do módulo 6 não responde:

```
RuntimeError: indice feito com paraphrase-multilingual-MiniLM-L12-v2, mas a busca usa palavras/512
```

É melhor do que subir. Com outro embedder de mesma dimensão, a conta funcionaria e a busca devolveria trechos ao acaso, sem nenhum erro.

**Por que o handler aceita o `body` em base64?** Porque o API Gateway decide pelo tipo de conteúdo, e um `curl -d` sem cabeçalho pode chegar codificado. Tratando só texto, o JSON não abriria, e a pessoa levaria um 400 por um pedido correto. Um corpo que não é JSON dá 400, e uma rota que não existe dá 404, os dois sem carregar o índice.

**Que erros do Bedrock viram o quê?**

| Código | Resposta | Por quê |
|---|---|---|
| `ThrottlingException`, `ServiceUnavailableException`, `ModelTimeoutException`, `ModelNotReadyException`, `InternalServerException` | 503 | passa sozinho: tente de novo |
| `AccessDeniedException` | 503, com a dica do que liberar | falta configurar a conta |
| `ValidationException` | 500 | o pedido que montamos está errado: é bug |

Nenhum vira 400: 400 é erro de quem perguntou, e isso é conferido antes de chamar o modelo.

**Na AWS**, se fizer o deploy: 20 perguntas seguidas devem dar alguns 429, do limite de taxa. No CloudWatch Logs Insights, `stats sum(entrada), sum(saida), avg(segundos) by modelo` soma o uso. Depois, `destroy`.
