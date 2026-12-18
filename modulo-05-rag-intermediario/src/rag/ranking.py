"""Escolher, juntar e reordenar resultados."""

from collections.abc import Callable

import numpy as np

from .tipos import Trecho


def top_k(
    pontuacoes: np.ndarray, trechos: list[Trecho], k: int, filtro: dict | None = None
) -> list[Trecho]:
    """Os k trechos de maior nota. Nota -inf quer dizer "fora da disputa".

    TODO 2: aplique o filtro. Ex.: {"vigente": True, "area": "rh"} so aceita trechos em que
    TODOS os campos batem (getattr(trecho, campo) == valor).
      - Filtre ANTES de escolher os k: de a nota -np.inf a quem nao passa. Se filtrar
        depois, os k melhores podem ser todos do manual antigo, e nao sobra nada.
      - Trabalhe em uma copia; nao altere o array recebido.
    """
    if filtro:
        raise NotImplementedError("TODO 2: filtro em top_k")
    ordem = np.argsort(-pontuacoes, kind="stable")[:k]
    return [trechos[i] for i in ordem if pontuacoes[i] != -np.inf]


def rrf(listas: list[list[Trecho]], k: int = 60) -> list[Trecho]:
    """Reciprocal Rank Fusion: junta varias listas ordenadas em uma.

    TODO 4: a nota de cada trecho e a soma de 1 / (k + posicao) em cada lista em que ele
    aparece, com a posicao comecando em 1. Devolva do maior para o menor, sem repeticao.

    Por que usar a posicao e nao a nota? Cosseno vai de -1 a 1, e BM25 pode dar 3 ou 30.
    Somar os dois direto faria o BM25 mandar sozinho. Posicao e comparavel sempre.
    """
    raise NotImplementedError("TODO 4: rrf")


def reordenar(
    pontuar: Callable[[str, list[str]], list[float]], pergunta: str, candidatos: list[Trecho], k: int
) -> list[Trecho]:
    """Reranking: uma segunda leitura, lenta e cuidadosa, so dos finalistas.

    TODO 5: implemente.
      - pontuar(pergunta, [textos]) devolve uma nota por texto. Maior = mais relevante.
        Mande `texto_busca`, que inclui a secao.
      - Devolva os k melhores. Lista vazia devolve [] sem chamar pontuar.

    Embedding transforma pergunta e trecho em vetores SEPARADOS, e so depois compara. O
    cross-encoder le os dois JUNTOS, por isso entende negacao e detalhes. Mas precisa rodar
    de novo a cada par, entao nao serve para a base inteira.
    """
    raise NotImplementedError("TODO 5: reordenar")
