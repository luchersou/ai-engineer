"""Busca exata em memoria: compara a consulta com todos os vetores."""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Achado:
    texto: str
    similaridade: float  # cosseno


class IndiceMemoria:
    """Sem banco nenhum. Para alguns milhares de textos isto ja resolve."""

    def __init__(self, textos: list[str], vetores: np.ndarray) -> None:
        if len(textos) != len(vetores):
            raise ValueError("cada texto precisa de um vetor")
        self._textos = textos
        self._vetores = vetores  # (n, dimensoes), ja normalizados

    def buscar(self, consulta: np.ndarray, k: int = 3) -> list[Achado]:
        """Os k textos mais parecidos, do mais para o menos parecido."""
        # Vetores de tamanho 1: produto escalar = cosseno. Uma multiplicacao de matriz da
        # as n similaridades de uma vez, muito mais rapido que um `for` em Python.
        similaridades = self._vetores @ consulta
        ordem = np.argsort(-similaridades, kind="stable")[:k]  # argsort e crescente, dai o sinal
        return [Achado(self._textos[i], float(similaridades[i])) for i in ordem]
