"""Chunking com os splitters do LangChain."""

from langchain_core.documents import Document
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

TAMANHO = 400
TITULOS = [("#", "h1"), ("##", "h2"), ("###", "h3")]

# Mesmos separadores do chunk_recursivo do modulo 4. Overlap 0 para comparar igual com igual.
recursivo = RecursiveCharacterTextSplitter(
    chunk_size=TAMANHO, chunk_overlap=0, separators=["\n\n", "\n", ". ", " ", ""], keep_separator="end"
)


def _numerar(trechos: list[Document]) -> list[Document]:
    """Da a cada trecho um id "arquivo#n" (n conta dentro de cada arquivo).

    O EnsembleRetriever e o multi-query juntam listas e precisam saber quando dois trechos
    sao o mesmo. Sem id, o EnsembleRetriever compara pelo TEXTO, e dois trechos iguais de
    documentos diferentes (o manual de 2023 e o atual) viram um so.
    """
    vistos: dict[str, int] = {}
    for t in trechos:
        arquivo = t.metadata["arquivo"]
        t.metadata["id"] = f"{arquivo}#{vistos.get(arquivo, 0)}"
        vistos[arquivo] = vistos.get(arquivo, 0) + 1
    return trechos


def cortar_recursivo(documentos: list[Document]) -> list[Document]:
    """PRONTO. O baseline (modulo 4): corta por tamanho, ignorando os titulos."""
    return _numerar(recursivo.split_documents(documentos))


def cortar_por_estrutura(documentos: list[Document]) -> list[Document]:
    """TODO 2: o chunk_por_estrutura do modulo 5, com dois splitters prontos.

      1. Para cada documento, MarkdownHeaderTextSplitter(TITULOS, strip_headers=True)
         .split_text(doc.page_content) devolve um Document por secao, com os titulos
         abertos em metadata: {"h1": "Manual de Viagens", "h2": "3. Hospedagem"}.
      2. `recursivo.split_documents(...)` corta as secoes grandes. Ele copia o metadata
         para cada pedaco.
      3. Em cada pedaco:
         - metadata = metadata do documento original + "secao": "h1 > h2 > h3", so os
           niveis presentes ("" se nenhum). Tire as chaves h1/h2/h3 depois de montar.
         - page_content = f"{secao}\\n{texto}" (so o texto, se secao vazia). O modulo 5
           indexava a secao junto; aqui o que esta em page_content e o que e indexado.
      4. Devolva _numerar(todos).

    O splitter so conhece o texto: o metadata do documento original (arquivo, area,
    vigente) voce precisa levar junto. Esqueca isso e o filtro de vigencia para de funcionar
    sem erro nenhum, so com resultados piores.
    """
    raise NotImplementedError("TODO 2: cortar_por_estrutura")
