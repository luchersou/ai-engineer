"""TODO 2: embeddings com o Titan."""

import json

import numpy as np
from falsos import TitanFalso

from rag_aws.bedrock import MODELO_EMBEDDING, EmbedderTitan


def test_pedido():
    titan = TitanFalso()
    EmbedderTitan(titan).consulta("Qual o ramal?")
    pedido = titan.pedidos[0]
    assert pedido["modelId"] == MODELO_EMBEDDING
    assert json.loads(pedido["body"]) == {"inputText": "Qual o ramal?", "dimensions": 512, "normalize": True}


def test_vetor():
    v = EmbedderTitan(TitanFalso()).consulta("x")
    assert v.shape == (512,) and v.dtype == np.float32


def test_documentos_um_por_chamada():
    titan = TitanFalso()
    m = EmbedderTitan(titan).documentos(["a", "b", "c"])
    assert m.shape == (3, 512) and len(titan.pedidos) == 3
