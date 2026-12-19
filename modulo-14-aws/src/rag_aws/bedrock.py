"""O Bedrock: geracao pela Converse API (TODO 1) e embeddings com o Titan (TODO 2).

A Converse API e a mesma para todos os modelos do Bedrock (Claude, Nova, Llama, Mistral...): troca
o modelId e o resto do codigo fica. E o "provedores.py" do modulo 12, so que a AWS fez para voce.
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
    """TODO 1: uma chamada a cliente.converse(...) e a Resposta.

      Pedido:
        modelId=modelo
        system=[{"text": system}]
        messages=[{"role": "user", "content": [{"text": conteudo}]}]
        inferenceConfig={"maxTokens": max_tokens}
      (Sem temperature: o Opus 5.5 recusa parametros de amostragem.)

      Resposta (um dict):
        r["output"]["message"]["content"]  lista de blocos; junte os que tem a chave "text"
                                           (os de raciocinio vem como "reasoningContent": pule)
        r["usage"]["inputTokens"], r["usage"]["outputTokens"]
        r["stopReason"]                    "end_turn", "max_tokens", "content_filtered"...

      Erros: o boto3 levanta botocore.exceptions.ClientError; o codigo esta em
      erro.response["Error"]["Code"].
        - codigo em TEMPORARIOS: levante ErroProvedor(f"{modelo}: {codigo}") from erro
        - "AccessDeniedException": levante ErroProvedor com uma dica: o acesso ao modelo precisa
          ser liberado no console do Bedrock (ou a role da Lambda nao tem permissao)
        - qualquer outro (ValidationException...): deixe subir. E bug no pedido.
      stopReason "content_filtered" ou "guardrail_intervened": texto vazio vira
      "Não posso responder a essa pergunta." (nao e erro: o filtro agiu).
    """
    raise NotImplementedError("TODO 1: Converse API")


class EmbedderTitan:
    """Mesma cara do Embedder do modulo 6 (documentos / consulta), mas pelo Bedrock."""

    nome = f"{MODELO_EMBEDDING}/{DIMENSOES}"

    def __init__(self, cliente) -> None:
        self.cliente = cliente

    def _um(self, texto: str) -> np.ndarray:
        """TODO 2: o vetor de um texto.

          cliente.invoke_model(
              modelId=MODELO_EMBEDDING,
              body=json.dumps({"inputText": texto, "dimensions": DIMENSOES, "normalize": True}),
          )
        A resposta tem "body", um stream: json.loads(r["body"].read()) da {"embedding": [...], ...}.
        Devolva np.array(..., dtype=np.float32). Com normalize=True, o vetor ja vem com norma 1, e
        o cosseno vira um produto escalar.
        """
        raise NotImplementedError("TODO 2: embedding com o Titan")

    def documentos(self, textos: list[str]) -> np.ndarray:
        # O Titan v2 nao tem lote no invoke_model: um texto por chamada. Para milhares de
        # documentos, a Batch Inference do Bedrock sai pela metade do preco.
        return np.stack([self._um(t) for t in textos])

    def consulta(self, texto: str) -> np.ndarray:
        return self._um(texto)
