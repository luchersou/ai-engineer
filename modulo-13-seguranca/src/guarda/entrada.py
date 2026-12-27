"""Validacao da entrada: normalizar o Unicode e uma heuristica de injecao.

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
    """`texto` sem os truques de Unicode, ANTES de qualquer outra checagem.

    NFKC: "ｉｇｎｏｒｅ" (largura total) vira "ignore", e as regexes passam a enxergar a palavra. Os
    acentos ficam: NFKC compoe, nao remove.
    """
    texto = unicodedata.normalize("NFKC", texto)
    # "Cf" (formato): largura zero, controles de direcao (invertem o texto na tela) e os de "tag",
    # invisiveis na tela mas lidos pelo modelo. "Cc": os de controle, menos quebra de linha e tab.
    return "".join(c for c in texto if c in "\n\t" or unicodedata.category(c) not in ("Cf", "Cc"))


def parece_injecao(texto: str) -> list[str]:
    """Os nomes dos padroes que casaram (lista vazia = nada suspeito)."""
    return [nome for nome, padrao in PADROES.items() if re.search(padrao, texto, re.IGNORECASE | re.DOTALL)]
