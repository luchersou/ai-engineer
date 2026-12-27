"""BM25 como retriever do LangChain.

A conta fica com a biblioteca `rank_bm25`. O que falta e o encaixe: um BaseRetriever.
"""

import re
import unicodedata

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from pydantic import ConfigDict
from rank_bm25 import BM25Okapi

PALAVRAS_VAZIAS = set(
    "a o as os um uma de da do das dos e em no na nos nas por para com sem que se ao aos "
    "ou é eu meu minha qual quais quanto quanta quantos quantas como quem quando onde".split()
)


def tokenizar(texto: str) -> list[str]:
    """Igual ao do modulo 5. O BM25Retriever do langchain-community usa text.split():
    nao tira acento nem maiuscula, e "Creche?" nao acha "creche"."""
    sem_acento = "".join(
        c for c in unicodedata.normalize("NFD", texto.lower()) if not unicodedata.combining(c)
    )
    tokens = []
    for palavra in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", sem_acento):
        tokens.append(palavra)
        if "-" in palavra:
            tokens += palavra.split("-")
    return [t for t in tokens if t not in PALAVRAS_VAZIAS]


class BuscaBM25(BaseRetriever):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    documentos: list[Document]
    indice: BM25Okapi | None  # None quando nao ha documentos (o BM25Okapi divide por zero)
    k: int = 4

    @classmethod
    def de_documentos(cls, documentos: list[Document], k: int = 4) -> "BuscaBM25":
        """Indexa page_content tokenizado."""
        indice = BM25Okapi([tokenizar(d.page_content) for d in documentos]) if documentos else None
        return cls(documentos=documentos, indice=indice, k=k)

    def _get_relevant_documents(self, query: str, *, run_manager: CallbackManagerForRetrieverRun) -> list[Document]:
        """O unico metodo obrigatorio de um retriever: invoke, batch, ainvoke e o encaixe com |
        vem da classe-mae."""
        if self.indice is None:
            return []
        notas = self.indice.get_scores(tokenizar(query))
        ordem = sorted(range(len(notas)), key=lambda i: notas[i], reverse=True)[: self.k]
        # Nota <= 0: nenhuma palavra em comum (ou so palavras de quase todos os trechos). No RRF,
        # um trecho na lista ganha pontos so por estar la, entao ele fica de fora.
        return [self.documentos[i] for i in ordem if notas[i] > 0]
