"""Memoria de curto prazo: o que da conversa atual cabe no contexto.

Duas estrategias, e a segunda usa a primeira:

  janela      guarda os turnos mais recentes que cabem num orcamento de tokens. Simples, mas
              o que sai da janela some: "meu nome e Ana" no turno 1 nao existe no turno 30.
  compactar   quando a conversa passa de um limite, RESUME os turnos antigos e guarda so os
              recentes. O resumo perde detalhe, mas a informacao importante continua.

O detalhe que muda tudo e QUANDO a conversa muda. A API cacheia o prefixo da requisicao: se o
inicio da conversa e igual ao da requisicao anterior, ela le do cache (rapido e ~20x mais barato).
Uma janela que desliza um turno a cada pergunta muda o inicio TODA vez, e o cache nunca acerta.
Compactar em degraus (so quando estoura o limite, e de uma vez) muda o inicio raramente.
"""

from collections.abc import Callable

from .sessoes import Turno
from .tokens import tokens_mensagem


def tokens_turno(turno: Turno) -> int:
    return tokens_mensagem(turno.usuario) + tokens_mensagem(turno.assistente)


def janela(turnos: list[Turno], orcamento: int, contar: Callable[[Turno], int] = tokens_turno) -> list[Turno]:
    """Os turnos MAIS RECENTES cuja soma de tokens cabe em `orcamento`, na ordem original.

    A unidade e o Turno, nunca a mensagem: pergunta sem resposta confunde o modelo.
    """
    inicio, soma = len(turnos), 0
    for i in range(len(turnos) - 1, -1, -1):
        soma += contar(turnos[i])
        # O ultimo turno entra SEMPRE, mesmo grande demais: sem ele o modelo nao sabe do que se fala.
        if soma > orcamento and i < len(turnos) - 1:
            break  # para no primeiro que estoura: pular um turno deixaria um buraco na conversa
        inicio = i
    return turnos[inicio:]


def compactar(
    turnos: list[Turno],
    resumo: str,
    limite: int,
    manter: int,
    resumir: Callable[[str, list[Turno]], str],
    contar: Callable[[Turno], int] = tokens_turno,
) -> tuple[str, list[Turno]]:
    """Resume os turnos antigos quando a conversa passa de `limite` tokens. Devolve (resumo, turnos).

    `manter` e bem menor que `limite` de proposito: depois de compactar, a conversa tem folga para
    crescer varios turnos. Cada compactacao zera o cache da conversa e paga uma chamada ao modelo.
    """
    if sum(map(contar, turnos)) <= limite:
        return resumo, turnos  # nao mexer e o que mantem o cache valendo
    mantidos = janela(turnos, manter, contar)
    antigos = turnos[: len(turnos) - len(mantidos)]
    if not antigos:  # um unico turno enorme: nao ha o que resumir
        return resumo, turnos
    # O resumo anterior entra no novo: senao, cada compactacao esqueceria a passada.
    return resumir(resumo, antigos), mantidos
