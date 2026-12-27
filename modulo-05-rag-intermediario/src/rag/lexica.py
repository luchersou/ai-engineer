"""Busca por palavras com BM25: acha codigos, siglas e nomes que o embedding borra."""

import math
import re
import unicodedata
from collections import Counter

import numpy as np

PALAVRAS_VAZIAS = set(
    "a o as os um uma de da do das dos e em no na nos nas por para com sem que se ao aos "
    "ou é eu meu minha qual quais quanto quanta quantos quantas como quem quando onde".split()
)


def tokenizar(texto: str) -> list[str]:
    """Indice e consulta precisam passar pela MESMA funcao."""
    sem_acento = "".join(
        c for c in unicodedata.normalize("NFD", texto.lower()) if not unicodedata.combining(c)
    )
    tokens = []
    for palavra in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", sem_acento):
        tokens.append(palavra)
        if "-" in palavra:  # "auxilio-creche" tambem deve ser achado por "creche"
            tokens += palavra.split("-")
    return [t for t in tokens if t not in PALAVRAS_VAZIAS]


class BM25:
    def __init__(self, textos: list[str], k1: float = 1.5, b: float = 0.75) -> None:
        self.k1, self.b = k1, b
        self.documentos = [Counter(tokenizar(t)) for t in textos]  # palavra -> quantas vezes
        self.tamanhos = np.array([c.total() for c in self.documentos])
        self.tamanho_medio = float(self.tamanhos.mean()) if textos else 0.0
        # Em quantos documentos cada palavra aparece.
        self.frequencia = Counter(palavra for c in self.documentos for palavra in c)

    def pontuar(self, consulta: str) -> np.ndarray:
        """Uma nota por documento. Sem nenhuma palavra em comum, a nota e 0.

          - idf: palavra rara ("RN-5204") vale muito; comum ("empresa"), quase nada.
          - k1: a decima repeticao de uma palavra vale bem menos que a primeira.
          - b: documento longo leva desconto, porque contem de tudo.
        """
        total = len(self.documentos)
        notas = np.zeros(total)
        for palavra in set(tokenizar(consulta)):
            n = self.frequencia[palavra]
            if n == 0:
                continue
            idf = math.log(1 + (total - n + 0.5) / (n + 0.5))
            f = np.array([contagem[palavra] for contagem in self.documentos])
            tamanho = 1 - self.b + self.b * self.tamanhos / self.tamanho_medio
            notas += idf * (f * (self.k1 + 1)) / (f + self.k1 * tamanho)
        return notas
