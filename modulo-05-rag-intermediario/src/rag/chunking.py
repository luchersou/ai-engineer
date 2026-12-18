"""Tres jeitos de cortar: por tamanho, por estrutura e por significado.

Atencao: chunk_recursivo e uma solucao do TODO 2 do modulo 4.
"""

import re
from collections.abc import Callable

import numpy as np

TAMANHO = 400


def chunk_recursivo(
    texto: str, tamanho: int = TAMANHO, separadores: tuple[str, ...] = ("\n\n", "\n", ". ", " ")
) -> list[str]:
    """PRONTO: o corte do modulo 4, usado no baseline e dentro das secoes grandes."""
    if len(texto) <= tamanho:
        return [texto] if texto else []
    if not separadores:
        return [texto[i : i + tamanho] for i in range(0, len(texto), tamanho)]
    partes = texto.split(separadores[0])
    pedacos = [p + separadores[0] for p in partes[:-1]] + [p for p in partes[-1:] if p]
    chunks, atual = [], ""
    for pedaco in pedacos:
        if len(atual) + len(pedaco) <= tamanho:
            atual += pedaco
            continue
        if atual:
            chunks.append(atual)
            atual = ""
        if len(pedaco) <= tamanho:
            atual = pedaco
        else:
            chunks += chunk_recursivo(pedaco, tamanho, separadores[1:])
    return chunks + ([atual] if atual else [])


def chunk_por_estrutura(markdown: str, tamanho: int = TAMANHO) -> list[tuple[str, str]]:
    """Corta nos titulos e devolve pares (secao, texto).

    TODO 1: implemente. Percorra linha por linha:
      - Titulo e uma linha com 1 a 6 "#" seguidos de espaco (re.match(r"(#{1,6}) (.+)", linha)).
      - Guarde o caminho de titulos abertos. Um titulo de nivel 2 fecha os de nivel 2 ou mais
        e fica dentro do de nivel 1: "Manual > Hospedagem".
      - As outras linhas sao o corpo da secao atual.
      - Ao fim de cada secao, corte o corpo com chunk_recursivo(corpo.strip(), tamanho) e
        repita a mesma secao em cada pedaco. Use .strip() em cada pedaco.
      - Secao sem corpo nao gera chunk. Texto antes do primeiro titulo tem secao "".
      - O titulo NAO entra no texto: ele ja vai na secao.

    O ganho: um chunk nunca mistura dois assuntos, e cada um sabe de que assunto trata.
    """
    raise NotImplementedError("TODO 1: chunk_por_estrutura")


def chunk_semantico(
    texto: str, embutir: Callable[[list[str]], np.ndarray], tamanho: int = TAMANHO, percentil: int = 25
) -> list[str]:
    """PRONTO: corta onde o assunto muda, comparando o embedding de cada frase com a seguinte.

    Parece a opcao mais esperta, mas custa um embedding por frase e nem sempre ganha.
    Compare no experimento. Faz mais sentido em texto corrido, sem titulos (transcricoes).
    """
    frases = [f for f in re.split(r"(?<=[.!?])\s+", texto) if f.strip()]
    if len(frases) < 2:
        return frases
    v = embutir(frases)
    vizinhas = np.sum(v[:-1] * v[1:], axis=1)  # cosseno de cada frase com a proxima
    limite = np.percentile(vizinhas, percentil)  # corta nas quedas mais fortes
    chunks, atual = [], frases[0]
    for frase, similaridade in zip(frases[1:], vizinhas):
        if similaridade < limite or len(atual) + 1 + len(frase) > tamanho:
            chunks.append(atual)
            atual = frase
        else:
            atual += " " + frase
    return [*chunks, atual]
