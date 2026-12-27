"""Escolher, juntar e reordenar resultados."""

from collections.abc import Callable

import numpy as np

from .tipos import Trecho


def top_k(
    pontuacoes: np.ndarray, trechos: list[Trecho], k: int, filtro: dict | None = None
) -> list[Trecho]:
    """Os k trechos de maior nota. Nota -inf quer dizer "fora da disputa".

    Filtro ex.: {"vigente": True, "area": "rh"}; TODOS os campos precisam bater. Ele age
    ANTES de escolher os k: depois, os k melhores poderiam ser todos do manual antigo.
    """
    if filtro:
        passa = np.array(
            [all(getattr(t, campo) == valor for campo, valor in filtro.items()) for t in trechos],
            dtype=bool,
        )
        pontuacoes = np.where(passa, pontuacoes, -np.inf)  # cria uma copia: o original fica intacto
    ordem = np.argsort(-pontuacoes, kind="stable")[:k]
    return [trechos[i] for i in ordem if pontuacoes[i] != -np.inf]


def rrf(listas: list[list[Trecho]], k: int = 60) -> list[Trecho]:
    """Reciprocal Rank Fusion: junta varias listas ordenadas em uma.

    Cada trecho soma 1 / (k + posicao) em cada lista em que aparece. Por que a posicao e nao
    a nota? Cosseno vai de -1 a 1, e BM25 pode dar 3 ou 30: somar os dois direto faria o BM25
    mandar sozinho. O k suaviza a vantagem do primeiro lugar; 60 e o valor do artigo original.
    """
    notas: dict[Trecho, float] = {}
    for lista in listas:
        for posicao, trecho in enumerate(lista, start=1):
            notas[trecho] = notas.get(trecho, 0.0) + 1 / (k + posicao)
    return sorted(notas, key=notas.__getitem__, reverse=True)


def reordenar(
    pontuar: Callable[[str, list[str]], list[float]], pergunta: str, candidatos: list[Trecho], k: int
) -> list[Trecho]:
    """Reranking: uma segunda leitura, lenta e cuidadosa, so dos finalistas.

    Embedding transforma pergunta e trecho em vetores SEPARADOS, e so depois compara. O
    cross-encoder le os dois JUNTOS, por isso entende negacao e detalhes. Mas precisa rodar
    de novo a cada par, entao nao serve para a base inteira.
    """
    if not candidatos:
        return []
    # texto_busca e nao texto: a secao diz de que assunto o trecho trata.
    notas = pontuar(pergunta, [t.texto_busca for t in candidatos])
    # sorted e estavel: no empate vale a ordem da etapa anterior.
    ordem = sorted(range(len(candidatos)), key=lambda i: notas[i], reverse=True)
    return [candidatos[i] for i in ordem[:k]]
