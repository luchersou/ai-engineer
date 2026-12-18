"""Melhorar a PERGUNTA antes de buscar. Cada tecnica aqui custa uma chamada ao modelo."""

import json
from collections.abc import Callable

from .llm import chamar
from .ranking import rrf  # noqa: F401  (usado no TODO 6)
from .tipos import Trecho


def reescrever(cliente, historico: list[tuple[str, str]], pergunta: str) -> str:
    """Query rewriting, PRONTO: "e em Recife?" vira "Qual o limite de hotel em Recife?".

    E o que faltava no chat do modulo 4: a busca so ve um texto, entao ele precisa
    fazer sentido sozinho.
    """
    if not historico:
        return pergunta  # nada a resolver; economiza a chamada
    conversa = "\n".join(f"Usuario: {p}\nAssistente: {r}" for p, r in historico[-3:])
    return chamar(
        cliente,
        system="Reescreva a ultima pergunta do usuario para que ela seja entendida sem a conversa. "
        "Nao responda a pergunta. Se ela ja e clara sozinha, devolva-a igual. "
        "Devolva so a pergunta.",
        mensagem=f"<conversa>\n{conversa}\n</conversa>\n\nUltima pergunta: {pergunta}",
    ).texto.strip()


def gerar_variacoes(cliente, pergunta: str, n: int = 3) -> list[str]:
    """Multi-query, parte 1, PRONTO: outras formas de perguntar a mesma coisa."""
    g = chamar(
        cliente,
        system=f"Escreva {n} formas diferentes de fazer a mesma pergunta, para buscar em documentos "
        "internos de uma empresa. Varie o vocabulario e use termos formais, de manual.",
        mensagem=pergunta,
        schema={  # structured output: o mesmo do modulo 1
            "type": "object",
            "properties": {"perguntas": {"type": "array", "items": {"type": "string"}}},
            "required": ["perguntas"],
            "additionalProperties": False,
        },
    )
    return json.loads(g.texto)["perguntas"][:n]


def hyde(cliente, pergunta: str) -> str:
    """HyDE, PRONTO: inventa uma resposta e busca por ELA, em vez de pela pergunta.

    Uma resposta, mesmo com numeros errados, se parece mais com o documento do que a
    pergunta. O texto inventado serve so para buscar e nunca chega ao usuario.
    """
    return chamar(
        cliente,
        system="Escreva um paragrafo curto de um manual interno de empresa que responderia a pergunta. "
        "Pode inventar os detalhes.",
        mensagem=pergunta,
    ).texto.strip()


def buscar_com_variacoes(
    buscar: Callable[[str, int], list[Trecho]], pergunta: str, variacoes: list[str], k: int
) -> list[Trecho]:
    """Multi-query, parte 2: busca com cada texto e junta os resultados.

    TODO 6: implemente.
      - Busque k trechos para a pergunta ORIGINAL e para cada variacao. A original sempre
        entra: se o modelo entendeu errado, ela segura o resultado.
      - Nao repita a busca de textos iguais.
      - Junte com rrf e devolva os k primeiros.
    """
    raise NotImplementedError("TODO 6: buscar_com_variacoes")
