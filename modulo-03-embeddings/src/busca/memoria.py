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
        """Os k textos mais parecidos, do mais para o menos parecido.

        TODO 3: implemente sem `for` para calcular as similaridades.
          - Com vetores de tamanho 1, cosseno = produto escalar. Logo
            `self._vetores @ consulta` da as n similaridades de uma vez.
          - np.argsort ordena do MENOR para o maior.
          - Se k passar do total, devolva o que houver.
        """
        raise NotImplementedError("TODO 3: IndiceMemoria.buscar")
