import aws_cdk as cdk
import pytest
from aws_cdk import aws_lambda as lambda_
from aws_cdk.assertions import Template

from infra.pilha import PilhaRag

AMBIENTE = cdk.Environment(account="123456789012", region="us-east-1")


@pytest.fixture(scope="session")
def sintetizar():
    """Gera o template do CloudFormation de uma pilha, sem tocar na AWS."""
    def gerar(**opcoes) -> Template:
        app = cdk.App()
        pilha = PilhaRag(app, "Teste", codigo=lambda_.Code.from_inline("def handler(e, c): pass"),
                         modelo=opcoes.pop("modelo", "anthropic.claude-opus-5-5"), env=AMBIENTE, **opcoes)
        return Template.from_stack(pilha)

    return gerar
