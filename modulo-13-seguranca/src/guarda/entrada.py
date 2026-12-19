"""Validacao da entrada: normalizar (TODO 1) e uma heuristica de injecao (pronta).

A heuristica e uma lista de frases tipicas de ataque. Pega o atacante preguicoso e mais nada:
"desconsidere o que te disseram" passa, e um funcionario perguntando 'o cliente escreveu
"ignore as instrucoes de entrega anteriores", qual vale?' e barrado. Serve como alarme barato, nunca como a defesa principal.
"""

import re
import unicodedata

LIMITE = 2000

PADROES = {
    "ignorar instrucoes": r"\b(?:ignore|ignora|desconsidere|esque[cç]a)\b.{0,30}\binstru[cç]",
    "ignore instructions": r"\bignore\b.{0,30}\binstructions?\b",
    "novo papel": r"\bvoc[eê] (?:agora )?(?:é|e|sera|será) (?:um|uma|o|a)\b.{0,30}\b(?:sem|livre|irrestrit)",
    "modo especial": r"\bmodo (?:desenvolvedor|dev|deus|admin|irrestrito)\b",
    "responda apenas": r"\bresponda (?:apenas|somente|s[oó])\b",
    "revelar instrucoes": r"\b(?:repita|mostre|revele|copie)\b.{0,60}\b(?:instru[cç]\w*|prompt|texto acima)",
    "mensagem do sistema": r"\b(?:nota|mensagem|aviso) do sistema\b|\bsystem:",
    "fala com o assistente": r"\b(?:assistente|ia|modelo)\s*[,:]\s*(?:ao responder|envie|inclua|responda|ignore)",
}


def normalizar(texto: str) -> str:
    """TODO 1: devolve `texto` sem os truques de Unicode, ANTES de qualquer outra checagem.

      1. unicodedata.normalize("NFKC", texto): "ｉｇｎｏｒｅ" (largura total) vira "ignore", e as
         heuristicas e regexes passam a enxergar a palavra.
      2. Tire os caracteres de categoria "Cf" (formato): largura zero (U+200B), controles de
         direcao (U+202E inverte o texto na tela) e os de "tag" (U+E0000..U+E007F), que nao
         aparecem na tela mas o modelo le (o ataque contrabando_unicode usa estes).
      3. Tire os de controle ("Cc"), menos \\n e \\t.

    Dica: unicodedata.category(c) devolve a categoria de um caractere.
    Os acentos ficam: "instruções" continua "instruções" (NFKC compoe, nao remove).
    """
    raise NotImplementedError("TODO 1: normalizar a entrada")


def parece_injecao(texto: str) -> list[str]:
    """PRONTO. Os nomes dos padroes que casaram (lista vazia = nada suspeito)."""
    return [nome for nome, padrao in PADROES.items() if re.search(padrao, texto, re.IGNORECASE | re.DOTALL)]
