"""Modelos locais: embedding e reranker. PRONTO. Baixados uma vez para .cache/, na raiz."""

from pathlib import Path

import numpy as np

CACHE = str(Path(__file__).parents[3] / ".cache")

# Multilingue, cerca de 560 MB.
RERANKER = "BAAI/bge-reranker-v2-m3-int8"
# So ingles, 80 MB. Muito usado em tutoriais, e ruim em portugues: compare no experimento.
RERANKER_INGLES = "Xenova/ms-marco-MiniLM-L-6-v2"


class Embedder:
    def __init__(self) -> None:
        from fastembed import TextEmbedding  # import lento: so quando for usar

        self._modelo = TextEmbedding(
            "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", cache_dir=CACHE
        )

    @staticmethod
    def _normalizar(v: np.ndarray) -> np.ndarray:
        return v / np.linalg.norm(v, axis=-1, keepdims=True)

    def documentos(self, textos: list[str]) -> np.ndarray:
        return self._normalizar(np.array(list(self._modelo.passage_embed(textos))))

    def consulta(self, texto: str) -> np.ndarray:
        return self._normalizar(next(iter(self._modelo.query_embed(texto))))


class Reranker:
    def __init__(self, modelo: str = RERANKER) -> None:
        from fastembed.rerank.cross_encoder import TextCrossEncoder

        self._modelo = TextCrossEncoder(modelo, cache_dir=CACHE)

    def pontuar(self, pergunta: str, textos: list[str]) -> list[float]:
        return [float(nota) for nota in self._modelo.rerank(pergunta, textos)]
