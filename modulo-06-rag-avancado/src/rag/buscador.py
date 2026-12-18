"""Junta as pecas. PRONTO: cada tecnica e uma chave que liga e desliga."""

import json
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from .base import BM25, RAIZ, Embedder, Reranker, chunk_recursivo, rrf, secoes
from .corretivo import Busca, buscar_corretivo
from .grafo import buscar_no_grafo, carregar_grafo
from .pais import expandir_para_pais
from .tipos import Documento, Trecho

TAMANHO = 400
TAMANHO_FILHO = 200  # com parent-document, o trecho buscado pode ser bem menor


@dataclass(frozen=True)
class Config:
    estrutura: bool = True
    hibrida: bool = True
    rerank: bool = True
    pais: bool = True
    contexto: bool = True
    imagens: bool = True
    grafo: bool = True
    corretivo: bool = True
    candidatos: int = 10


_NADA = dict.fromkeys(("pais", "contexto", "imagens", "grafo", "corretivo"), False)
MODULO_4 = Config(estrutura=False, hibrida=False, rerank=False, **_NADA)
MODULO_5 = Config(**_NADA)


def _ler_json(nome: str) -> dict:
    return json.loads((RAIZ / "dados" / nome).read_text(encoding="utf-8"))


def criar_trechos(documentos: list[Documento], config: Config) -> list[Trecho]:
    contextos = _ler_json("contextos.json") if config.contexto else {}
    trechos = []
    for d in documentos:
        if not config.estrutura:
            trechos += [Trecho(t.strip(), d.arquivo) for t in chunk_recursivo(d.markdown, TAMANHO) if t.strip()]
            continue
        for secao, corpo in secoes(d.markdown):
            contexto = contextos.get(f"{d.arquivo}|{secao}", "")
            for texto in chunk_recursivo(corpo, TAMANHO_FILHO if config.pais else TAMANHO):
                if texto.strip():
                    trechos.append(Trecho(texto.strip(), d.arquivo, secao, contexto, corpo))
    if config.imagens:
        for arquivo, descricao in _ler_json("imagens.json").items():
            trechos.append(Trecho(descricao, arquivo, imagem=RAIZ / "documentos" / arquivo))
    return trechos


class Buscador:
    def __init__(
        self, documentos: list[Documento], config: Config, embedder: Embedder, reranker: Reranker | None
    ) -> None:
        self.config = config
        self._embedder = embedder
        self._reranker = reranker
        self.trechos = criar_trechos(documentos, config)
        textos = [t.texto_busca for t in self.trechos]
        self._vetores = embedder.documentos(textos)
        self._bm25 = BM25(textos)
        self.triplas = carregar_grafo(RAIZ / "dados" / "grafo.json") if config.grafo else []

    def _melhores(self, notas: np.ndarray) -> list[Trecho]:
        ordem = np.argsort(-notas, kind="stable")[: self.config.candidatos]
        return [self.trechos[i] for i in ordem if notas[i] != -np.inf]

    def classificar(self, pergunta: str) -> list[tuple[Trecho, float]]:
        """O funil do modulo 5. Devolve (trecho, nota), do melhor para o pior."""
        candidatos = self._melhores(self._vetores @ self._embedder.consulta(pergunta))
        if self.config.hibrida:
            notas = self._bm25.pontuar(pergunta)
            lexical = self._melhores(np.where(notas > 0, notas, -np.inf))
            candidatos = rrf([candidatos, lexical])[: self.config.candidatos]
        if not self.config.rerank:
            return [(t, 0.0) for t in candidatos]
        notas = self._reranker.pontuar(pergunta, [t.texto_busca for t in candidatos])
        return sorted(zip(candidatos, notas), key=lambda par: -par[1])

    def no_grafo(self, texto: str) -> list[Trecho]:
        return buscar_no_grafo(self.triplas, texto)

    def buscar(self, pergunta: str, k: int = 4, reformular: Callable[[str], str] | None = None) -> Busca:
        if self.config.corretivo:
            busca = buscar_corretivo(self.classificar, reformular, pergunta)
        else:
            busca = Busca([t for t, _ in self.classificar(pergunta)], "direto")
        trechos = expandir_para_pais(busca.trechos, k) if self.config.pais else busca.trechos[:k]
        fatos = self.no_grafo(pergunta) if self.config.grafo else []
        if fatos and not trechos:
            return Busca(fatos, "grafo")
        return Busca(fatos + trechos, busca.caminho)
