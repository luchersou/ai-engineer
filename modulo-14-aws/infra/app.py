"""A aplicacao CDK: le as opcoes e monta a pilha. PRONTO.

    npx aws-cdk@2 synth                                         eco + palavras (sem Bedrock)
    npx aws-cdk@2 synth -c gerador=bedrock -c embedder=titan    o RAG completo
    npx aws-cdk@2 deploy -c email=voce@exemplo.com ...          (ver README antes!)

O codigo da Lambda vem de dist/lambda (uv run python scripts/empacotar.py).
"""

import os
from pathlib import Path

import aws_cdk as cdk
from aws_cdk import aws_lambda as lambda_

from infra.pilha import PilhaRag

PACOTE = Path(__file__).parents[1] / "dist" / "lambda"

# Pela CLI (npx aws-cdk@2 synth), ela diz onde escrever; rodando direto, vai para cdk.out.
app = cdk.App(outdir=None if os.getenv("CDK_OUTDIR") else "cdk.out")
if not PACOTE.exists():
    raise SystemExit("Falta o pacote da Lambda: rode `uv run python scripts/empacotar.py` antes.")
PilhaRag(
    app, "RagModulo14",
    codigo=lambda_.Code.from_asset(str(PACOTE)),
    modelo=app.node.try_get_context("modelo") or "anthropic.claude-opus-5-5",
    embedder=app.node.try_get_context("embedder") or "palavras",
    gerador=app.node.try_get_context("gerador") or "eco",
    email_alerta=app.node.try_get_context("email"),
    limite_dolares=float(app.node.try_get_context("limite") or 1),
    env=cdk.Environment(account=os.getenv("CDK_DEFAULT_ACCOUNT"), region=os.getenv("CDK_DEFAULT_REGION", "us-east-1")),
)
app.synth()
