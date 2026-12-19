"""A Lambda. O API Gateway chama `handler(event, context)` a cada requisicao. TODO 4.

Configuracao por variaveis de ambiente (o CDK preenche):
  INDICE     s3://bucket/indice/rag.npz (ou um caminho local)
  EMBEDDER   palavras | local | titan
  GERADOR    eco | bedrock
  MODELO     id do modelo no Bedrock (so com GERADOR=bedrock)
"""

import base64
import json
import os
import re
import time
from dataclasses import asdict, dataclass
from typing import Any

from . import bedrock
from .embedders import criar_embedder
from .indice import Indice, carregar
from .rag import responder

LIMITE = 2000


def eco(system: str, conteudo: str) -> bedrock.Resposta:
    """Um 'modelo' de mentira: devolve a primeira frase da primeira fonte. Gratis."""
    m = re.search(r"<fonte id=\"1\"[^>]*>\n(.*?)</fonte>", conteudo, re.DOTALL)
    linhas = [l for l in (m.group(1) if m else "").splitlines() if l.strip() and not l.startswith("#")]
    frase = re.split(r"(?<=[.!?])\s", linhas[0], maxsplit=1)[0] if linhas else ""
    return bedrock.Resposta(f"Segundo a fonte [1]: {frase}", "eco", 0, 0)


@dataclass
class Dependencias:
    indice: Indice
    embedder: Any
    gerar: Any
    modelo: str


_DEPS: Dependencias | None = None


def dependencias() -> Dependencias:
    """PRONTO. Monta tudo UMA vez por container (fora do caminho de cada requisicao).

    Clientes do boto3 e o indice ficam em variavel global: o cold start paga, as requisicoes
    seguintes no mesmo container reaproveitam.
    """
    global _DEPS
    if _DEPS is None:
        import boto3

        gerador = os.environ.get("GERADOR", "eco")
        modelo = os.environ.get("MODELO", bedrock.MODELO_PADRAO)
        cliente_bedrock = boto3.client("bedrock-runtime") if "titan" in os.environ.get("EMBEDDER", "") or gerador == "bedrock" else None
        indice_uri = os.environ["INDICE"]
        indice = carregar(indice_uri, boto3.client("s3") if indice_uri.startswith("s3://") else None)
        embedder = criar_embedder(os.environ.get("EMBEDDER", "palavras"), cliente_bedrock)
        if indice.embedder != embedder.nome:
            raise RuntimeError(f"indice feito com {indice.embedder}, mas a busca usa {embedder.nome}")
        if gerador == "bedrock":
            gerar = lambda system, conteudo: bedrock.gerar(cliente_bedrock, modelo, system, conteudo)  # noqa: E731
        else:
            gerar, modelo = eco, "eco"
        _DEPS = Dependencias(indice, embedder, gerar, modelo)
    return _DEPS


def usar(deps: Dependencias | None) -> None:
    """PRONTO. Para os testes: troca as dependencias (None volta a montar do ambiente)."""
    global _DEPS
    _DEPS = deps


def resposta(status: int, dados: dict) -> dict:
    """PRONTO. O formato que o API Gateway (HTTP API, payload 2.0) espera de volta."""
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json; charset=utf-8"},
        "body": json.dumps(dados, ensure_ascii=False),
    }


def registrar(**campos) -> None:
    """PRONTO. Uma linha JSON por requisicao: o CloudWatch Logs Insights consulta por campo
    (ex.: stats sum(entrada), sum(saida) by modelo). E a metrica barata, sem Prometheus."""
    print(json.dumps(campos, ensure_ascii=False))


def handler(event: dict, context) -> dict:
    """TODO 4: trata uma requisicao do API Gateway.

    O evento (HTTP API, payload 2.0) traz, entre muitas outras coisas:
      event["requestContext"]["http"]["method"]   "POST", "GET"
      event["requestContext"]["http"]["path"]     "/perguntar"
      event.get("body")                           texto (ou None)
      event.get("isBase64Encoded")                se True, o body vem em base64: decodifique

    Rotas:
      GET  /saude      -> 200 {"ok": true, "modelo": deps.modelo}
      POST /perguntar  -> corpo JSON {"pergunta": "..."}
                          JSON invalido, sem "pergunta", nao-texto, vazia ou > LIMITE -> 400 {"erro": "..."}
                          ok -> 200 asdict(responder(pergunta, deps.indice, deps.embedder, deps.gerar))
                          bedrock.ErroProvedor -> 503 {"erro": str(erro)}
      qualquer outra   -> 404 {"erro": "rota nao encontrada"}

    Use dependencias() (so quando precisar: o 404 e o 400 nao devem carregar o indice) e
    resposta(status, dados). Num POST /perguntar que respondeu, chame registrar(...) com pelo
    menos modelo, entrada, saida e segundos (o tempo do responder).
    """
    raise NotImplementedError("TODO 4: handler da Lambda")
