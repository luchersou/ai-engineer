"""Abordagem 1, PRONTA: pedir JSON por favor e torcer.

Funciona quase sempre, e esse e o problema: o "quase" aparece em producao.
O modelo pode embrulhar o JSON em ```json, escrever "Claro! Aqui esta:" ou errar um campo.
"""

from .llm import Geracao, chamar
from .prompts import INSTRUCAO_JSON, SYSTEM


def gerar(cliente, mensagens: list[dict]) -> Geracao:
    return chamar(cliente, system=SYSTEM + INSTRUCAO_JSON, mensagens=mensagens)
