"""Gera, valida e, se preciso, tenta de novo."""

from collections.abc import Callable
from dataclasses import dataclass

from pydantic import ValidationError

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
    """Valida e, se falhar, mostra o erro ao modelo e tenta de novo, ate max_tentativas.

    Repetir a mesma pergunta e torcer desperdicaria a informacao mais util: o motivo da falha.
    RespostaInutilizavel sobe direto: recusa ou corte nao se resolve repetindo.
    """
    mensagens = montar_mensagens(texto, few_shot)
    entrada = saida = 0
    ultimo_erro: ValidationError | None = None
    for tentativa in range(1, max_tentativas + 1):
        g = gerar(cliente, mensagens)
        entrada += g.tokens_entrada
        saida += g.tokens_saida
        try:
            return Resultado(Vaga.model_validate_json(g.texto), tentativa, entrada, saida)
        except ValidationError as erro:
            ultimo_erro = erro
            mensagens += [
                {"role": "assistant", "content": g.conteudo},  # o que ele respondeu
                {"role": "user", "content": (
                    f"O JSON nao passou na validacao:\n{erro}\n\n"
                    "Devolva o JSON completo de novo, corrigindo so esse problema. "
                    "Nao invente dados: se o anuncio nao diz, use null ou nao_informado."
                )},
            ]
    raise ExtracaoFalhou(f"sem uma vaga valida em {max_tentativas} tentativas: {ultimo_erro}") from ultimo_erro
