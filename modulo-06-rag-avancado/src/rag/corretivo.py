"""Corrective RAG e Self-RAG: o pipeline desconfia de si mesmo.

Corrective RAG confere a BUSCA, antes de gerar. Self-RAG confere a RESPOSTA, depois.
(Versoes simplificadas: o Self-RAG do artigo original treina o modelo para se avaliar, e o
CRAG tem um nivel intermediario e recorre a busca na web.)
"""

from collections.abc import Callable
from dataclasses import dataclass

from .tipos import Trecho

# Nota minima do reranker para um trecho contar como relevante. Calibrada com as perguntas
# do modulo 5: as que tinham resposta ficaram acima de -5,4; as sem resposta, abaixo de -7,2.
# Vale SO para este reranker. Trocou o modelo, calibre de novo.
CORTE = -6.0

NAO_SEI = "Não encontrei essa informação nos documentos."


@dataclass
class Busca:
    trechos: list[Trecho]
    caminho: str  # "direto", "reformulado" ou "sem_resposta"


def buscar_corretivo(
    classificar: Callable[[str], list[tuple[Trecho, float]]],
    reformular: Callable[[str], str] | None,
    pergunta: str,
    corte: float = CORTE,
) -> Busca:
    """TODO 3: implemente.

      1. classificar(pergunta) devolve pares (trecho, nota), do melhor para o pior. Fique so
         com os de nota >= corte. Sobrou algum? Devolva Busca(trechos, "direto").
      2. Nenhum: se houver `reformular`, refaca a pergunta UMA vez e classifique de novo.
         Achou? Busca(trechos, "reformulado").
      3. Ainda nada, ou sem `reformular`: Busca([], "sem_resposta").

    Ate o modulo 5, a busca sempre entregava k trechos, mesmo inuteis. Contexto ruim e um
    convite para o modelo inventar.
    """
    raise NotImplementedError("TODO 3: buscar_corretivo")


@dataclass
class Critica:
    sustentada: bool
    problema: str = ""


def gerar_com_autocritica(
    gerar: Callable[[str | None], str],
    criticar: Callable[[str], Critica],
    max_tentativas: int = 2,
) -> str:
    """TODO 4: implemente.

      - gerar(None) escreve a primeira resposta. criticar(resposta) diz se as fontes a sustentam.
      - Sustentada: devolva. Se nao, chame gerar(critica.problema), para a nova versao
        saber o que corrigir, e critique de novo.
      - Esgotou max_tentativas (contando a primeira): devolva NAO_SEI. Uma resposta
        reprovada nunca chega ao usuario.
      - Se a resposta for NAO_SEI, devolva direto, sem criticar: nao ha o que conferir.
    """
    raise NotImplementedError("TODO 4: gerar_com_autocritica")
