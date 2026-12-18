"""Etapa 3, embedding. PRONTO: e o modelo local do modulo 3."""

from pathlib import Path

import numpy as np


class Embedder:
    dimensoes = 384

    def __init__(self) -> None:
        from fastembed import TextEmbedding  # import lento: so quando for usar

        self._modelo = TextEmbedding(
            "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
            cache_dir=str(Path(__file__).parents[3] / ".cache"),  # na raiz, dividido entre modulos
        )

    @staticmethod
    def _normalizar(v: np.ndarray) -> np.ndarray:
        return v / np.linalg.norm(v, axis=-1, keepdims=True)

    def documentos(self, textos: list[str]) -> np.ndarray:
        return self._normalizar(np.array(list(self._modelo.passage_embed(textos))))

    def consulta(self, texto: str) -> np.ndarray:
        return self._normalizar(next(iter(self._modelo.query_embed(texto))))
