"""Texto vira vetor. Modelo local e modelo por API atras da mesma interface."""

from pathlib import Path
from typing import Protocol

import numpy as np

from .similaridade import normalizar


class Embedder(Protocol):
    nome: str
    dimensoes: int

    # Dois metodos porque alguns modelos tratam pergunta e documento de forma diferente.
    def documentos(self, textos: list[str]) -> np.ndarray: ...  # (n, dimensoes)
    def consulta(self, texto: str) -> np.ndarray: ...  # (dimensoes,)


class EmbedderLocal:
    """Roda na CPU, sem chave. Baixa cerca de 220 MB na primeira vez."""

    nome = "local"
    dimensoes = 384

    def __init__(self) -> None:
        from fastembed import TextEmbedding  # import lento: so quando for usar

        self._modelo = TextEmbedding(
            "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",  # entende portugues
            cache_dir=str(Path(__file__).parents[3] / ".cache"),
        )

    def documentos(self, textos: list[str]) -> np.ndarray:
        # Este modelo devolve vetores de tamanho ~4,5. Normalizando, produto escalar = cosseno.
        return normalizar(np.array(list(self._modelo.passage_embed(textos))))

    def consulta(self, texto: str) -> np.ndarray:
        return normalizar(next(iter(self._modelo.query_embed(texto))))


class EmbedderOpenAI:
    """Por API. A Anthropic nao tem modelo de embedding proprio, por isso aqui e OpenAI."""

    nome = "openai"
    dimensoes = 1536
    modelo = "text-embedding-3-small"

    def __init__(self, cliente=None) -> None:
        if cliente is None:
            from openai import OpenAI

            cliente = OpenAI()
        self._cliente = cliente

    def documentos(self, textos: list[str]) -> np.ndarray:
        # A lista inteira em UMA chamada: uma por texto seria muito mais lento.
        r = self._cliente.embeddings.create(model=self.modelo, input=textos)
        # Ordem trocada ligaria vetores aos textos errados, sem dar erro nenhum.
        itens = sorted(r.data, key=lambda item: item.index)
        return np.array([item.embedding for item in itens], dtype=np.float32)

    def consulta(self, texto: str) -> np.ndarray:
        return self.documentos([texto])[0]


EMBEDDERS = {"local": EmbedderLocal, "openai": EmbedderOpenAI}
