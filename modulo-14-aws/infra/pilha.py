"""A infraestrutura do RAG na AWS, em CDK (Python). TODO 5 (permissoes) e TODO 6 (custo).

    Internet -> API Gateway (HTTP API) -> Lambda (rag_aws.handler) -> Bedrock
                                              \\-> S3 (indice/rag.npz)

O CDK gera um template do CloudFormation; o CloudFormation cria os recursos. `cdk synth` gera o
template sem criar nada (e de graca), `cdk deploy` cria, `cdk destroy` apaga.
"""

from aws_cdk import CfnOutput, Duration, RemovalPolicy, Stack
from aws_cdk import aws_apigatewayv2 as apigw
from aws_cdk import aws_apigatewayv2_integrations as integracoes
from aws_cdk import aws_budgets as budgets
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_logs as logs
from aws_cdk import aws_s3 as s3
from constructs import Construct

MODELO_EMBEDDING = "amazon.titan-embed-text-v2:0"
CHAVE_INDICE = "indice/rag.npz"
PREFIXOS_PERFIL = ("us.", "eu.", "apac.", "global.")  # perfis de inferencia entre regioes


def arns_do_modelo(modelo: str, regiao: str, conta: str) -> list[str]:
    """PRONTO. Os ARNs que o IAM precisa para chamar `modelo`.

    Modelo direto ("anthropic.claude-opus-5-5"): o ARN do foundation model na regiao.
    Perfil de inferencia ("us.anthropic.claude-opus-5-5"): o ARN do perfil na sua conta, mais o
    foundation model em qualquer regiao (o perfil pode mandar a chamada para outra regiao).
    """
    for prefixo in PREFIXOS_PERFIL:
        if modelo.startswith(prefixo):
            return [
                f"arn:aws:bedrock:{regiao}:{conta}:inference-profile/{modelo}",
                f"arn:aws:bedrock:*::foundation-model/{modelo.removeprefix(prefixo)}",
            ]
    return [f"arn:aws:bedrock:{regiao}::foundation-model/{modelo}"]


class PilhaRag(Stack):
    def __init__(
        self,
        scope: Construct,
        id: str,
        *,
        codigo: lambda_.Code,
        modelo: str,
        embedder: str = "palavras",       # palavras | titan
        gerador: str = "eco",             # eco | bedrock
        email_alerta: str | None = None,
        limite_dolares: float = 1.0,
        **kwargs,
    ) -> None:
        super().__init__(scope, id, **kwargs)

        self.bucket = s3.Bucket(
            self, "Documentos",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            enforce_ssl=True,
            # Estudo: o `cdk destroy` apaga o bucket e o que tem dentro. Em producao: RETAIN.
            removal_policy=RemovalPolicy.DESTROY,
            auto_delete_objects=True,
        )

        self.funcao = lambda_.Function(
            self, "Rag",
            runtime=lambda_.Runtime.PYTHON_3_12,
            architecture=lambda_.Architecture.ARM_64,  # Graviton: ~20% mais barato por GB-segundo
            handler="rag_aws.handler.handler",
            code=codigo,
            memory_size=512,
            timeout=Duration.seconds(30),
            environment={
                "INDICE": f"s3://{self.bucket.bucket_name}/{CHAVE_INDICE}",
                "EMBEDDER": embedder,
                "GERADOR": gerador,
                "MODELO": modelo,
            },
            log_group=logs.LogGroup(
                self, "Logs",
                retention=logs.RetentionDays.ONE_WEEK,  # log guardado para sempre tambem e cobrado
                removal_policy=RemovalPolicy.DESTROY,
            ),
        )

        self.permissoes(modelo, embedder, gerador)

        self.api = apigw.HttpApi(self, "Api", create_default_stage=False)
        integracao = integracoes.HttpLambdaIntegration("Lambda", self.funcao)
        self.api.add_routes(path="/perguntar", methods=[apigw.HttpMethod.POST], integration=integracao)
        self.api.add_routes(path="/saude", methods=[apigw.HttpMethod.GET], integration=integracao)

        self.protecoes_de_custo(email_alerta, limite_dolares)

        CfnOutput(self, "Url", value=self.api.api_endpoint)
        CfnOutput(self, "Bucket", value=self.bucket.bucket_name)

    def permissoes(self, modelo: str, embedder: str, gerador: str) -> None:
        """TODO 5: o minimo que a Lambda precisa, e nada mais.

          - S3: so LER, e so o prefixo do indice: self.bucket.grant_read(self.funcao, "indice/*").
            (grant_read_write, ou s3:* em "*", funcionaria igual... ate alguem achar uma injecao
            no RAG que faca a Lambda apagar ou trocar o indice.)
          - Bedrock: se gerador == "bedrock" ou embedder == "titan", UMA PolicyStatement com
            actions=["bedrock:InvokeModel"] e resources = so os ARNs dos modelos usados:
              gerador bedrock -> arns_do_modelo(modelo, self.region, self.account)
              embedder titan  -> arns_do_modelo(MODELO_EMBEDDING, self.region, self.account)
            Adicione com self.funcao.add_to_role_policy(iam.PolicyStatement(...)).
            (A Converse API usa a permissao bedrock:InvokeModel.)
          - Com eco + palavras, nenhuma permissao de Bedrock: a Lambda nem consegue chamar.
        """
        raise NotImplementedError("TODO 5: permissoes minimas")

    def protecoes_de_custo(self, email_alerta: str | None, limite_dolares: float) -> None:
        """TODO 6: o que impede uma conta de estudo de virar uma fatura.

          - O estagio "$default" da API, com limite de taxa:
              self.api.add_stage("Padrao", stage_name="$default", auto_deploy=True,
                                 throttle=apigw.ThrottleSettings(rate_limit=2, burst_limit=5))
            Uma URL publica sem limite e um convite: alguem acha, e cada requisicao chama o Bedrock.
            Acima do limite, o API Gateway responde 429 sozinho, sem acordar a Lambda.
          - Se email_alerta: um orcamento mensal (budgets.CfnBudget) de `limite_dolares`, que manda
            e-mail quando o gasto REAL passa de 80% do limite:
              budget=budgets.CfnBudget.BudgetDataProperty(
                  budget_type="COST", time_unit="MONTHLY",
                  budget_limit=budgets.CfnBudget.SpendProperty(amount=limite_dolares, unit="USD"))
              notifications_with_subscribers=[budgets.CfnBudget.NotificationWithSubscribersProperty(
                  notification=budgets.CfnBudget.NotificationProperty(
                      notification_type="ACTUAL", comparison_operator="GREATER_THAN",
                      threshold=80, threshold_type="PERCENTAGE"),
                  subscribers=[budgets.CfnBudget.SubscriberProperty(subscription_type="EMAIL", address=email_alerta)])]
            O orcamento AVISA, nao bloqueia: quem para o gasto e voce (cdk destroy).
        """
        raise NotImplementedError("TODO 6: protecoes de custo")
