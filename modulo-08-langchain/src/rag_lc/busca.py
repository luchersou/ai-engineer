"""O funil do modulo 5, montado com pecas do LangChain. PRONTO.

Compare com modulo-05-rag-intermediario/src/rag/buscador.py: a mesma Config, as mesmas
etapas. A diferenca e que cada etapa e um Runnable, e o funil inteiro tambem: recebe a
pergunta (str) e devolve list[Document].
"""

from dataclasses import dataclass

from langchain_classic.retrievers import EnsembleRetriever
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.runnables import Runnable, RunnableLambda, RunnableParallel, RunnablePassthrough
from langchain_core.vectorstores import InMemoryVectorStore

from .corte import cortar_por_estrutura, cortar_recursivo
from .lexica import BuscaBM25
from .modelos import Reordenador


@dataclass(frozen=True)
class Config:
    chunking: str = "estrutura"  # recursivo | estrutura
    so_vigentes: bool = True
    hibrida: bool = True
    rerank: bool = True
    candidatos: int = 10


BASELINE = Config(chunking="recursivo", so_vigentes=False, hibrida=False, rerank=False)


def cortar(documentos: list[Document], config: Config) -> list[Document]:
    return cortar_por_estrutura(documentos) if config.chunking == "estrutura" else cortar_recursivo(documentos)


def indexar(trechos: list[Document], embeddings: Embeddings) -> InMemoryVectorStore:
    """Calcula os embeddings uma vez. Varias configs podem reusar o mesmo indice."""
    loja = InMemoryVectorStore(embeddings)
    loja.add_documents(trechos, ids=[t.metadata["id"] for t in trechos])
    return loja


def montar_buscador(
    trechos: list[Document],
    loja: InMemoryVectorStore,
    config: Config,
    reranker: Reordenador | None = None,
    k: int = 4,
    area: str | None = None,
) -> Runnable[str, list[Document]]:
    def passa(doc: Document) -> bool:
        return (not config.so_vigentes or doc.metadata["vigente"]) and area in (None, doc.metadata["area"])

    n = config.candidatos if config.rerank else k  # quantos saem do funil rapido
    # Na hibrida, cada lista vem mais funda que n: o RRF precisa de profundidade para
    # que um trecho em 6o numa lista e 2o na outra possa subir. (Igual ao modulo 5.)
    fundo = max(k, config.candidatos) if config.hibrida else n

    # Filtro: o InMemoryVectorStore aceita uma funcao, aplicada ANTES de escolher os k.
    # (No PGVector, o filtro e um dict que vira WHERE; cada vector store tem o seu formato.)
    funil: Runnable = loja.as_retriever(search_kwargs={"k": fundo, "filter": passa})

    if config.hibrida:
        # O BM25 nao tem filtro: ele so recebe os trechos que passam.
        lexical = BuscaBM25.de_documentos([t for t in trechos if passa(t)], k=fundo)
        # RRF pronto. id_key: sem ele, junta trechos de texto igual (ver corte._numerar).
        funil = EnsembleRetriever(retrievers=[funil, lexical], weights=[0.5, 0.5], id_key="id")
        # O Ensemble devolve a UNIAO das duas listas (ate 2 x fundo). Corta em n.
        funil = funil | RunnableLambda(lambda docs: docs[:n])

    return com_rerank(funil, reranker, k) if config.rerank else funil


def com_rerank(etapa: Runnable, reranker: Reordenador, k: int) -> Runnable[str, list[Document]]:
    """Poe o reranker depois de qualquer etapa que receba a pergunta e devolva documentos.

    O reranker precisa dos documentos E da pergunta. RunnableParallel roda os dois ramos
    com a mesma entrada e devolve um dict: {"docs": [...], "pergunta": "..."}.
    (O jeito "classico" seria ContextualCompressionRetriever, que so aceita um BaseRetriever
    como base, e nao um funil montado com |.)
    """
    reranker = reranker.model_copy(update={"top_n": k})
    return RunnableParallel(docs=etapa, pergunta=RunnablePassthrough()) | RunnableLambda(
        lambda x: list(reranker.compress_documents(x["docs"], x["pergunta"]))
    )
