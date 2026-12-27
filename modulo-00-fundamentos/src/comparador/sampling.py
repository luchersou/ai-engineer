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

    O token que cruza o limite ENTRA: sem isso, um top_p pequeno deixaria a lista vazia.
    """
    escolhidos: dict[str, float] = {}
    soma = 0.0
    for token, p in sorted(probs.items(), key=lambda item: item[1], reverse=True):
        escolhidos[token] = p
        soma += p
        if soma >= top_p:
            break
    # Renormaliza: o que sobrou precisa somar 1 de novo para poder ser sorteado.
    return {token: p / soma for token, p in escolhidos.items()}
