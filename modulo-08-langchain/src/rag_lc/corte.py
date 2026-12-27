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
    """O baseline (modulo 4): corta por tamanho, ignorando os titulos."""
    return _numerar(recursivo.split_documents(documentos))


def cortar_por_estrutura(documentos: list[Document]) -> list[Document]:
    """O chunk_por_estrutura do modulo 5, com dois splitters prontos em sequencia:
    um corta nos titulos, o outro corta por tamanho o que ainda ficou grande."""
    por_titulo = MarkdownHeaderTextSplitter(TITULOS, strip_headers=True)
    trechos = []
    for doc in documentos:
        # split_text devolve um Document por secao, com os titulos abertos em metadata:
        # {"h1": "Manual de Viagens", "h2": "3. Hospedagem"}. split_documents os copia.
        for pedaco in recursivo.split_documents(por_titulo.split_text(doc.page_content)):
            secao = " > ".join(pedaco.metadata[h] for _, h in TITULOS if h in pedaco.metadata)
            texto = pedaco.page_content.strip()
            trechos.append(Document(
                # O que esta em page_content e o que e indexado, entao a secao vai junto.
                f"{secao}\n{texto}" if secao else texto,
                # O splitter so conhece o texto: o metadata original tem que ser levado a mao.
                # Sem ele, o filtro de vigencia para de funcionar, e sem erro nenhum.
                metadata={**doc.metadata, "secao": secao},
            ))
    return _numerar(trechos)
