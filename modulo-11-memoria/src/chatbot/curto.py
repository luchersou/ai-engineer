"""Memoria de curto prazo: o que da conversa atual cabe no contexto.

Duas estrategias, e o TODO 2 usa a do TODO 1:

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
    """TODO 1: os turnos MAIS RECENTES cuja soma de tokens cabe em `orcamento`.

      - Percorra do fim para o comeco, somando contar(turno). Pare no primeiro que estoura.
      - Devolva na ordem original (mais antigo primeiro).
      - O ultimo turno entra SEMPRE, mesmo que sozinho passe do orcamento: sem ele o modelo nao
        sabe do que se estava falando agora. (Se nem ele cabe, o problema e outro: avise ou corte o
        texto, mas nao responda sem contexto.)
      - Nunca corte um turno pela metade: pergunta sem resposta (ou resposta sem pergunta)
        confunde o modelo. Por isso a unidade aqui e o Turno, nao a mensagem.

    Lista vazia devolve lista vazia.
    """
    raise NotImplementedError("TODO 1: janela")


def compactar(
    turnos: list[Turno],
    resumo: str,
    limite: int,
    manter: int,
    resumir: Callable[[str, list[Turno]], str],
    contar: Callable[[Turno], int] = tokens_turno,
) -> tuple[str, list[Turno]]:
    """TODO 2: resume os turnos antigos quando a conversa passa de `limite` tokens.

      - Soma de contar(t) dos turnos <= limite: devolva (resumo, turnos) SEM MUDAR NADA, nem
        chamar `resumir`. Nao mexer e o que mantem o cache valendo.
      - Passou do limite:
          mantidos = janela(turnos, manter, contar)     # os recentes, que continuam inteiros
          antigos  = o resto, do comeco ate o primeiro mantido
          novo     = resumir(resumo, antigos)           # junta o resumo anterior com os antigos
          devolva (novo, mantidos)
      - Se `antigos` ficar vazio (um unico turno enorme), nao ha o que resumir: devolva sem mudar.

    Repare na escolha de `manter` (bem menor que `limite`): depois de compactar, a conversa tem
    folga para crescer varios turnos antes da proxima compactacao. Cada compactacao zera o cache
    da conversa; quanto mais raras, melhor. E o `resumir` chama um modelo: custa dinheiro.
    """
    raise NotImplementedError("TODO 2: compactar")
