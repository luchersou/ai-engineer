"""O Bedrock: geracao pela Converse API e embeddings com o Titan.

A Converse API e a mesma para todos os modelos do Bedrock (Claude, Nova, Llama, Mistral...): troca
o modelId e o resto do codigo fica. E o "provedores.py" do modulo 12, so que feito pela AWS.
O preco e o formato: e o formato da AWS, nao o da Anthropic (veja a comparacao no README).
"""

import json
from dataclasses import dataclass

import numpy as np
from botocore.exceptions import ClientError

MODELO_PADRAO = "anthropic.claude-opus-5-5"
MODELO_EMBEDDING = "amazon.titan-embed-text-v2:0"
DIMENSOES = 512  # o Titan v2 aceita 256, 512 ou 1024: menos dimensoes, indice menor e mais rapido

# Erros em que vale tentar de novo mais tarde (ou outro modelo). O resto e erro seu.
TEMPORARIOS = {
    "ThrottlingException",
    "ServiceUnavailableException",
    "ModelTimeoutException",
    "ModelNotReadyException",
    "InternalServerException",
}


class ErroProvedor(Exception):
    """O Bedrock nao respondeu agora (limite, instabilidade). A API devolve 503."""


@dataclass(frozen=True)
class Resposta:
    texto: str
    modelo: str
    entrada: int
    saida: int


def gerar(cliente, modelo: str, system: str, conteudo: str, max_tokens: int = 1500) -> Resposta:
    """Uma chamada a Converse API."""
    try:
        r = cliente.converse(
            modelId=modelo,
            system=[{"text": system}],
            messages=[{"role": "user", "content": [{"text": conteudo}]}],
            inferenceConfig={"maxTokens": max_tokens},  # sem temperature: o Opus 5.5 recusa
        )
    except ClientError as erro:
        codigo = erro.response["Error"]["Code"]
        if codigo in TEMPORARIOS:
            raise ErroProvedor(f"{modelo}: {codigo}") from erro
        if codigo == "AccessDeniedException":
            raise ErroProvedor(
                f"{modelo}: sem acesso. Libere o modelo no console do Bedrock e confira a role da Lambda"
            ) from erro
        raise  # ValidationException etc.: bug no pedido, que tem que aparecer
    # Os blocos de raciocinio vem como "reasoningContent": so os de "text" sao a resposta.
    texto = "".join(b["text"] for b in r["output"]["message"]["content"] if "text" in b)
    if not texto and r["stopReason"] in ("content_filtered", "guardrail_intervened"):
        texto = "Não posso responder a essa pergunta."  # nao e erro: o filtro agiu
    return Resposta(texto, modelo, r["usage"]["inputTokens"], r["usage"]["outputTokens"])


class EmbedderTitan:
    """Mesma cara do Embedder do modulo 6 (documentos / consulta), mas pelo Bedrock."""

    nome = f"{MODELO_EMBEDDING}/{DIMENSOES}"

    def __init__(self, cliente) -> None:
        self.cliente = cliente

    def _um(self, texto: str) -> np.ndarray:
        r = self.cliente.invoke_model(
            modelId=MODELO_EMBEDDING,
            # normalize: o vetor ja vem com norma 1, e o cosseno vira um produto escalar.
            body=json.dumps({"inputText": texto, "dimensions": DIMENSOES, "normalize": True}),
        )
        return np.array(json.loads(r["body"].read())["embedding"], dtype=np.float32)  # body e um stream

    def documentos(self, textos: list[str]) -> np.ndarray:
        # O Titan v2 nao tem lote no invoke_model: um texto por chamada. Para milhares de
        # documentos, a Batch Inference do Bedrock sai pela metade do preco.
        return np.stack([self._um(t) for t in textos])

    def consulta(self, texto: str) -> np.ndarray:
        return self._um(texto)
