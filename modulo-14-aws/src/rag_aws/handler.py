"""A Lambda. O API Gateway chama `handler(event, context)` a cada requisicao.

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
    """Monta tudo UMA vez por container (fora do caminho de cada requisicao).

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
    """Para os testes: troca as dependencias (None volta a montar do ambiente)."""
    global _DEPS
    _DEPS = deps


def resposta(status: int, dados: dict) -> dict:
    """O formato que o API Gateway (HTTP API, payload 2.0) espera de volta."""
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json; charset=utf-8"},
        "body": json.dumps(dados, ensure_ascii=False),
    }


def registrar(**campos) -> None:
    """Uma linha JSON por requisicao: o CloudWatch Logs Insights consulta por campo
    (ex.: stats sum(entrada), sum(saida) by modelo). E a metrica barata, sem Prometheus."""
    print(json.dumps(campos, ensure_ascii=False))


def ler_pergunta(event: dict) -> str:
    """A pergunta do corpo. Levanta ValueError, com a mensagem para o cliente, se nao servir."""
    corpo = event.get("body") or ""
    try:
        if event.get("isBase64Encoded"):  # o API Gateway decide pelo tipo de conteudo
            corpo = base64.b64decode(corpo)
        dados = json.loads(corpo)
    except ValueError:  # JSON, base64 ou UTF-8 invalido: os tres sao ValueError
        raise ValueError("o corpo precisa ser JSON") from None
    pergunta = dados.get("pergunta") if isinstance(dados, dict) else None
    if not isinstance(pergunta, str) or not pergunta.strip():
        raise ValueError('mande {"pergunta": "..."}')
    if len(pergunta) > LIMITE:
        raise ValueError(f"pergunta com mais de {LIMITE} caracteres")
    return pergunta


def handler(event: dict, context) -> dict:
    """Trata uma requisicao do API Gateway (HTTP API, payload 2.0).

    dependencias() so e chamada nas rotas que precisam: 404 e 400 nao carregam o indice.
    """
    http = event["requestContext"]["http"]
    rota = (http["method"], http["path"])
    if rota == ("GET", "/saude"):
        return resposta(200, {"ok": True, "modelo": dependencias().modelo})
    if rota != ("POST", "/perguntar"):
        return resposta(404, {"erro": "rota nao encontrada"})

    try:
        pergunta = ler_pergunta(event)
    except ValueError as erro:
        return resposta(400, {"erro": str(erro)})

    deps = dependencias()
    inicio = time.perf_counter()
    try:
        r = responder(pergunta, deps.indice, deps.embedder, deps.gerar)
    except bedrock.ErroProvedor as erro:
        registrar(modelo=deps.modelo, erro=str(erro))
        return resposta(503, {"erro": str(erro)})
    # A pergunta NAO vai para o log: pode ter dado pessoal, e o log fica guardado.
    registrar(modelo=r.modelo, entrada=r.entrada, saida=r.saida, segundos=round(time.perf_counter() - inicio, 3))
    return resposta(200, asdict(r))
