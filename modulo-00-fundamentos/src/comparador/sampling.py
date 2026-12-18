"""Sampling na mao: como o proximo token e sorteado.

O modelo nao devolve uma palavra, devolve uma nota (logit) para cada token possivel.
O sampling transforma essas notas em probabilidades e sorteia.
"""

import math


def softmax(logits: dict[str, float], temperature: float = 1.0) -> dict[str, float]:
    """Notas viram probabilidades. Dividir pela temperatura muda o contraste entre elas.

    temperature < 1 favorece ainda mais o favorito; > 1 aproxima todos.
    """
    if temperature <= 0:  # limite da formula: o favorito leva tudo (greedy)
        favorito = max(logits, key=logits.__getitem__)
        return {token: float(token == favorito) for token in logits}
    pesos = {token: math.exp(nota / temperature) for token, nota in logits.items()}
    soma = sum(pesos.values())
    return {token: peso / soma for token, peso in pesos.items()}


def aplicar_top_p(probs: dict[str, float], top_p: float) -> dict[str, float]:
    """Mantem so o menor grupo de tokens mais provaveis cuja soma alcanca top_p.

    TODO 5: implemente.
      1. Ordene do mais para o menos provavel.
      2. Va acumulando ate a soma ser >= top_p. O token que cruza o limite ENTRA.
      3. Descarte o resto e renormalize, para as probabilidades somarem 1 de novo.
    """
    raise NotImplementedError("TODO 5: aplicar_top_p")
