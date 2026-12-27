"""Tres jeitos de cortar: por tamanho, por estrutura e por significado."""

import re
from collections.abc import Callable

import numpy as np

TAMANHO = 400


def chunk_recursivo(
    texto: str, tamanho: int = TAMANHO, separadores: tuple[str, ...] = ("\n\n", "\n", ". ", " ")
) -> list[str]:
    """O corte do modulo 4, usado no baseline e dentro das secoes grandes."""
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

    `secao` e o caminho de titulos, ex.: "Manual > Hospedagem". O ganho: um chunk nunca
    mistura dois assuntos, e cada um sabe de que assunto trata.
    """
    chunks: list[tuple[str, str]] = []
    abertos: list[tuple[int, str]] = []  # pilha de (nivel, titulo)
    corpo: list[str] = []

    def fechar_secao() -> None:
        secao = " > ".join(titulo for _, titulo in abertos)
        # Secao grande vira varios pedacos, e todos repetem o caminho.
        for pedaco in chunk_recursivo("\n".join(corpo).strip(), tamanho):
            if pedaco.strip():
                chunks.append((secao, pedaco.strip()))
        corpo.clear()

    for linha in markdown.splitlines():
        titulo = re.match(r"(#{1,6}) (.+)", linha)
        if not titulo:
            corpo.append(linha)
            continue
        fechar_secao()  # antes de mexer na pilha: o corpo era da secao anterior
        nivel = len(titulo[1])
        while abertos and abertos[-1][0] >= nivel:
            abertos.pop()  # um titulo fecha os do mesmo nivel e os mais fundos
        abertos.append((nivel, titulo[2].strip()))
    fechar_secao()
    return chunks


def chunk_semantico(
    texto: str, embutir: Callable[[list[str]], np.ndarray], tamanho: int = TAMANHO, percentil: int = 25
) -> list[str]:
    """Corta onde o assunto muda, comparando o embedding de cada frase com a seguinte.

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
