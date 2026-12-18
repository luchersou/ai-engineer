"""Junta as pecas. PRONTO: cada melhoria e uma chave que liga e desliga.

Em memoria, sem banco: sao menos de 100 trechos, e o foco aqui e qualidade de busca.
O README mostra como cada parte fica no Postgres.
"""

from dataclasses import dataclass

import numpy as np

from .chunking import chunk_por_estrutura, chunk_recursivo, chunk_semantico
from .lexica import BM25
from .modelos import Embedder, Reranker
from .ranking import reordenar, rrf, top_k
from .tipos import Documento, Trecho


@dataclass(frozen=True)
class Config:
    chunking: str = "estrutura"  # recursivo | estrutura | semantico
    so_vigentes: bool = True
    hibrida: bool = True
    rerank: bool = True
    candidatos: int = 10  # quantos passam para a etapa seguinte


BASELINE = Config(chunking="recursivo", so_vigentes=False, hibrida=False, rerank=False)


def cortar(documentos: list[Documento], chunking: str, embedder: Embedder) -> list[Trecho]:
    trechos = []
    for d in documentos:
        if chunking == "estrutura":
            pares = chunk_por_estrutura(d.markdown)
        elif chunking == "semantico":
            pares = [("", t) for t in chunk_semantico(d.markdown, embedder.documentos)]
        else:
            pares = [("", t) for t in chunk_recursivo(d.markdown)]
        trechos += [Trecho(t.strip(), d.arquivo, d.area, d.vigente, s) for s, t in pares if t.strip()]
    return trechos


class Buscador:
    def __init__(
        self, documentos: list[Documento], config: Config, embedder: Embedder, reranker: Reranker | None = None
    ) -> None:
        self.config = config
        self._embedder = embedder
        self._reranker = reranker
        self.trechos = cortar(documentos, config.chunking, embedder)
        textos = [t.texto_busca for t in self.trechos]
        self._vetores = embedder.documentos(textos)
        self._bm25 = BM25(textos) if config.hibrida else None

    def vetorial(self, texto: str, k: int, filtro: dict | None) -> list[Trecho]:
        return top_k(self._vetores @ self._embedder.consulta(texto), self.trechos, k, filtro)

    def lexical(self, texto: str, k: int, filtro: dict | None) -> list[Trecho]:
        notas = self._bm25.pontuar(texto)
        # Nota 0 = nenhuma palavra em comum. Esse trecho nao pode ganhar pontos no RRF.
        return top_k(np.where(notas > 0, notas, -np.inf), self.trechos, k, filtro)

    def candidatos(self, texto: str, k: int, area: str | None = None) -> list[Trecho]:
        """Etapa rapida: vetorial, ou vetorial + BM25."""
        filtro = {}
        if self.config.so_vigentes:
            filtro["vigente"] = True
        if area:
            filtro["area"] = area
        if not self.config.hibrida:
            return self.vetorial(texto, k, filtro)
        n = max(k, self.config.candidatos)
        return rrf([self.vetorial(texto, n, filtro), self.lexical(texto, n, filtro)])[:k]

    def finalizar(self, pergunta: str, candidatos: list[Trecho], k: int) -> list[Trecho]:
        """Etapa lenta: reranking, se ligado. Compara sempre com a pergunta original."""
        if self.config.rerank:
            return reordenar(self._reranker.pontuar, pergunta, candidatos, k)
        return candidatos[:k]

    def buscar(self, pergunta: str, k: int = 4, area: str | None = None) -> list[Trecho]:
        n = self.config.candidatos if self.config.rerank else k
        return self.finalizar(pergunta, self.candidatos(pergunta, n, area), k)
