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
    """Fica so com o que passa do corte; se nada passar, reformula UMA vez; senao, desiste.

    Ate o modulo 5, a busca sempre entregava k trechos, mesmo inuteis. Contexto ruim e um
    convite para o modelo inventar.
    """
    def relevantes(texto: str) -> list[Trecho]:
        return [t for t, nota in classificar(texto) if nota >= corte]

    if trechos := relevantes(pergunta):
        return Busca(trechos, "direto")
    # Uma vez so: cada tentativa custa uma chamada ao modelo e outra busca inteira.
    if reformular and (trechos := relevantes(reformular(pergunta))):
        return Busca(trechos, "reformulado")
    return Busca([], "sem_resposta")


@dataclass
class Critica:
    sustentada: bool
    problema: str = ""


def gerar_com_autocritica(
    gerar: Callable[[str | None], str],
    criticar: Callable[[str], Critica],
    max_tentativas: int = 2,
) -> str:
    """Gera, confere se as fontes sustentam a resposta e, se nao, corrige com a critica em maos.

    Uma resposta reprovada nunca chega ao usuario: esgotadas as tentativas, devolve NAO_SEI.
    """
    problema: str | None = None
    for _ in range(max_tentativas):
        resposta = gerar(problema)
        if resposta == NAO_SEI:
            return resposta  # nao ha afirmacao para conferir
        critica = criticar(resposta)
        if critica.sustentada:
            return resposta
        problema = critica.problema  # a proxima versao sabe o que corrigir
    return NAO_SEI
