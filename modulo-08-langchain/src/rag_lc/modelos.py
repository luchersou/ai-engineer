"""Modelos locais embrulhados nas interfaces do LangChain.

Por que escrever o embrulho em vez de importar: os prontos (FastEmbedEmbeddings,
CrossEncoderReranker) estao no `langchain-community`, que esta sendo descontinuado, ou
puxam o PyTorch inteiro. A interface e pequena: dois metodos.
"""

from collections.abc import Callable, Sequence
from pathlib import Path

from langchain_core.callbacks import Callbacks
from langchain_core.documents import BaseDocumentCompressor, Document
from langchain_core.embeddings import Embeddings

CACHE = str(Path(__file__).parents[3] / ".cache")  # o mesmo dos modulos 3 a 7
EMBEDDING = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
RERANKER = "BAAI/bge-reranker-v2-m3-int8"


class EmbeddingsLocais(Embeddings):
    """PRONTO. Qualquer coisa com estes dois metodos serve para qualquer vector store."""

    def __init__(self, modelo: str = EMBEDDING) -> None:
        from fastembed import TextEmbedding  # import lento: so quando for usar

        self._modelo = TextEmbedding(modelo, cache_dir=CACHE)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [v.tolist() for v in self._modelo.passage_embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        return next(iter(self._modelo.query_embed(text))).tolist()


class CrossEncoder:
    """PRONTO. O reranker do modulo 5: devolve uma nota por texto."""

    def __init__(self, modelo: str = RERANKER) -> None:
        from fastembed.rerank.cross_encoder import TextCrossEncoder

        self._modelo = TextCrossEncoder(modelo, cache_dir=CACHE)

    def pontuar(self, pergunta: str, textos: list[str]) -> list[float]:
        return [float(n) for n in self._modelo.rerank(pergunta, textos)]


class Reordenador(BaseDocumentCompressor):
    """Reranking no formato do LangChain. "Compressor" e o nome que o LangChain da a
    qualquer etapa que recebe documentos e a pergunta e devolve menos documentos."""

    pontuar: Callable[[str, list[str]], list[float]]
    top_n: int = 4

    def compress_documents(
        self, documents: Sequence[Document], query: str, callbacks: Callbacks | None = None
    ) -> Sequence[Document]:
        """TODO 4: implemente.

          - Lista vazia: devolva [] sem chamar pontuar.
          - notas = self.pontuar(query, [d.page_content for d in documents])
          - Devolva os top_n de maior nota, do maior para o menor.
          - Cada um sai como uma COPIA com metadata["nota_rerank"] = nota. Nao altere os
            documentos recebidos: o mesmo Document pode estar em outra lista (o vector store
            devolve os objetos dele), e mexer nele muda o resultado de outra busca.
            Dica: Document(page_content=..., metadata={**d.metadata, ...}).

        Compare com o reordenar do modulo 5: a logica e a mesma. O ganho e o encaixe: agora
        ele entra em qualquer cadeia que aceite um compressor.
        """
        raise NotImplementedError("TODO 4: Reordenador.compress_documents")
