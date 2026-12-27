"""Trabalho de LLM feito UMA vez, na indexacao, e gravado em dados/*.json.

E a troca central deste modulo: pagar na preparacao para buscar melhor, e barato, depois.
"""

import base64
import json
from pathlib import Path

from .llm import chamar, texto_de

SYSTEM_CONTEXTO = (
    "Escreva uma frase curta, em portugues, que situe o trecho dentro do documento, para "
    "melhorar a busca por ele. Cite nomes, numeros e datas que identificam o documento e que "
    "o trecho nao repete. Responda so com a frase."
)


def montar_pedido_de_contexto(documento: str, trecho: str) -> list[dict]:
    """Contextual retrieval: a lista `messages` que pede o contexto de UM trecho.

    Por que dois blocos e nesta ordem? Um documento com 50 trechos e enviado 50 vezes. Com
    prompt caching, da segunda em diante a API cobra so uma fracao do preco pelo que ja viu. Mas o
    cache vale para o COMECO identico do pedido: o que muda (o trecho) tem que ficar depois.
    Documentos curtos demais (o minimo depende do modelo) nao entram no cache.
    """
    return [{
        "role": "user",
        "content": [
            {
                "type": "text",
                "text": f"<documento>\n{documento}\n</documento>",
                "cache_control": {"type": "ephemeral"},  # guarda tudo ate aqui
            },
            {"type": "text", "text": f"<trecho>\n{trecho}\n</trecho>"},
        ],
    }]


def gerar_contexto(cliente, documento: str, trecho: str) -> str:
    """A frase que situa o trecho; vai para o indice, nao para a resposta."""
    r = chamar(cliente, system=SYSTEM_CONTEXTO, mensagens=montar_pedido_de_contexto(documento, trecho))
    return texto_de(r).strip()


def bloco_de_imagem(caminho: Path) -> dict:
    dados = base64.standard_b64encode(caminho.read_bytes()).decode()
    return {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": dados}}


def descrever_imagem(cliente, caminho: Path) -> str:
    """RAG multimodal: a imagem e achada pelo texto da descricao.

    A descricao serve para BUSCAR. Na hora de responder, o modelo recebe a imagem de
    verdade, porque toda descricao deixa algo de fora.
    """
    r = chamar(
        cliente,
        system="Descreva a imagem em um paragrafo, em portugues, para que ela seja encontrada em uma "
        "busca. Transcreva todos os numeros, nomes e rotulos, e diga o que chama atencao.",
        mensagens=[{"role": "user", "content": [bloco_de_imagem(caminho)]}],
    )
    return texto_de(r).strip()


SCHEMA_TRIPLAS = {
    "type": "object",
    "properties": {
        "triplas": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {p: {"type": "string"} for p in ("origem", "relacao", "destino")},
                "required": ["origem", "relacao", "destino"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["triplas"],
    "additionalProperties": False,
}


def extrair_triplas(cliente, documento: str) -> list[dict]:
    """GraphRAG: texto vira fatos no formato (origem, relacao, destino)."""
    r = chamar(
        cliente,
        system="Extraia do documento as relacoes entre pessoas, equipes, sistemas, clientes, contratos, "
        "lugares, ramais e codigos. Use sempre o mesmo nome para a mesma entidade, sem artigo. "
        "A frase 'origem relacao destino' deve fazer sentido, ex.: 'Ana / lidera a equipe / Sul'. "
        "Extraia so o que esta escrito.",
        mensagens=[{"role": "user", "content": f"<documento>\n{documento}\n</documento>"}],
        schema=SCHEMA_TRIPLAS,
    )
    return json.loads(texto_de(r))["triplas"]
