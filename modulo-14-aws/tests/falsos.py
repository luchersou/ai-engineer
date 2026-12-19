"""Pecas de apoio: clientes do boto3 com respostas roteirizadas, um indice pequeno."""

import io
import json

import boto3
import numpy as np
from botocore.stub import Stubber

from rag_aws.embedders import EmbedderPalavras
from rag_aws.indice import Indice

CREDENCIAIS = {"region_name": "us-east-1", "aws_access_key_id": "teste", "aws_secret_access_key": "teste"}


def bedrock_roteirizado():
    """Um cliente bedrock-runtime de verdade, mas sem rede: o Stubber responde e confere os pedidos."""
    cliente = boto3.client("bedrock-runtime", **CREDENCIAIS)
    return cliente, Stubber(cliente)


def resposta_converse(*blocos, entrada=120, saida=30, parada="end_turn"):
    return {
        "output": {"message": {"role": "assistant", "content": list(blocos)}},
        "stopReason": parada,
        "usage": {"inputTokens": entrada, "outputTokens": saida, "totalTokens": entrada + saida},
        "metrics": {"latencyMs": 900},
    }


class TitanFalso:
    """Imita cliente.invoke_model do Titan: vetor previsivel e registro dos pedidos."""

    def __init__(self, dimensoes=512):
        self.pedidos, self.dimensoes = [], dimensoes

    def invoke_model(self, **pedido):
        self.pedidos.append(pedido)
        v = np.zeros(self.dimensoes)
        v[len(self.pedidos) % self.dimensoes] = 1.0
        return {"body": io.BytesIO(json.dumps({"embedding": v.tolist(), "inputTextTokenCount": 5}).encode())}


TEXTOS = [
    ("ti-suporte.md, Atendimento", "O suporte atende pelo ramal 2200, de segunda a sexta."),
    ("contrato-2024-017.md, Prazos", "A entrega da Farmácias Vida é feita em até 24 horas depois da coleta."),
    ("relatorio-filiais.md, Custos", "O custo por entrega em Recife é de R$ 23,60."),
]


def indice_pequeno() -> Indice:
    e = EmbedderPalavras()
    return Indice([r for r, _ in TEXTOS], [t for _, t in TEXTOS], e.documentos([t for _, t in TEXTOS]), e.nome)
