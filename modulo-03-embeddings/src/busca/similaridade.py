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

    E o produto escalar sem o efeito do tamanho dos vetores.
    """
    tamanhos = np.linalg.norm(a) * np.linalg.norm(b)
    if tamanhos == 0:
        return 0.0  # vetor todo zero nao tem direcao; sem isto, a divisao daria nan
    return float(np.dot(a, b) / tamanhos)


def distancia_euclidiana(a: np.ndarray, b: np.ndarray) -> float:
    """Distancia em linha reta: o tamanho do vetor diferenca. Aqui MENOR = mais parecido."""
    return float(np.linalg.norm(a - b))
