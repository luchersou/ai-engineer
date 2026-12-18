"""As tres formas de comparar dois vetores."""

import numpy as np


def produto_escalar(a: np.ndarray, b: np.ndarray) -> float:
    """Direcao E tamanho contam. O mais barato de calcular. Maior = mais parecido."""
    return float(np.dot(a, b))


def normalizar(v: np.ndarray) -> np.ndarray:
    """Deixa cada vetor com tamanho 1, sem mudar a direcao. Aceita um vetor ou uma matriz."""
    normas = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.where(normas == 0, 1, normas)


def cosseno(a: np.ndarray, b: np.ndarray) -> float:
    """So a direcao conta: de -1 (oposto) a 1 (mesma direcao). Maior = mais parecido.

    TODO 1a: produto escalar dividido pelo produto dos tamanhos (np.linalg.norm).
    Se algum vetor for todo zero, devolva 0.0 em vez de dividir por zero.
    """
    raise NotImplementedError("TODO 1a: cosseno")


def distancia_euclidiana(a: np.ndarray, b: np.ndarray) -> float:
    """Distancia em linha reta. Atencao: aqui MENOR = mais parecido.

    TODO 1b: o tamanho do vetor diferenca (a - b).
    """
    raise NotImplementedError("TODO 1b: distancia_euclidiana")
