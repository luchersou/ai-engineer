"""Gera, valida e, se preciso, tenta de novo."""

from collections.abc import Callable
from dataclasses import dataclass

from pydantic import ValidationError  # noqa: F401  (usado no TODO 4)

from .llm import Geracao
from .prompts import montar_mensagens
from .schema import Vaga

# ingenuo.gerar e estruturado.gerar tem esta assinatura, entao sao intercambiaveis.
Gerador = Callable[..., Geracao]


@dataclass
class Resultado:
    vaga: Vaga
    tentativas: int
    tokens_entrada: int  # soma de todas as tentativas: retry custa dinheiro
    tokens_saida: int


class ExtracaoFalhou(RuntimeError):
    """Acabaram as tentativas sem uma Vaga valida."""


def extrair(cliente, texto: str, gerar: Gerador, few_shot: bool = False) -> Resultado:
    """Uma tentativa so. JSON invalido levanta pydantic.ValidationError."""
    g = gerar(cliente, montar_mensagens(texto, few_shot))
    # model_validate_json cobre os dois erros: JSON quebrado e JSON fora do contrato.
    vaga = Vaga.model_validate_json(g.texto)
    return Resultado(vaga, 1, g.tokens_entrada, g.tokens_saida)


def extrair_com_retry(
    cliente, texto: str, gerar: Gerador, few_shot: bool = False, max_tentativas: int = 3
) -> Resultado:
    """TODO 4: valide e, se falhar, mostre o erro ao modelo e tente de novo.

    Repetir a mesma pergunta e torcer desperdica a informacao mais util que voce tem:
    o motivo da falha. A cada ValidationError, acrescente duas mensagens a conversa:
        {"role": "assistant", "content": g.conteudo}        # o que ele respondeu
        {"role": "user", "content": <erro + pedido para corrigir>}

    - str(erro) ja diz o campo e o motivo. Peca o JSON completo de novo, so com o
      problema corrigido e sem inventar dados.
    - Some os tokens de todas as tentativas.
    - Esgotou max_tentativas: levante ExtracaoFalhou com o ultimo erro (`raise ... from erro`).
    - Nao capture RespostaInutilizavel: recusa ou corte nao se resolve repetindo.
    """
    raise NotImplementedError("TODO 4: extrair_com_retry")
