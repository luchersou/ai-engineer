"""Arquivo vira Document do LangChain. Os documentos sao os do modulo 5, lidos de la.

ler_pdf e ler_html sao iguais aos do modulo 5. O que muda e o embrulho: um BaseLoader.
"""

import json
import re
from collections.abc import Iterator
from pathlib import Path

from bs4 import BeautifulSoup
from langchain_core.document_loaders import BaseLoader
from langchain_core.documents import Document
from pypdf import PdfReader

MODULO_5 = Path(__file__).parents[3] / "modulo-05-rag-intermediario"


def ler_pdf(caminho: Path) -> str:
    """Titulos do PDF viram "## ". O PyPDFLoader do LangChain devolve texto corrido, sem eles."""
    linhas = [
        linha.strip()
        for pagina in PdfReader(caminho).pages
        for linha in pagina.extract_text().splitlines()
        if linha.strip()
    ]
    saida = [f"# {linhas[0]}\n\n"]
    for linha in linhas[1:]:
        if re.fullmatch(r"\d+\. .{1,50}[^.]", linha):
            saida.append(f"\n\n## {linha}\n\n")
        else:
            saida.append(linha + ("\n\n" if linha.endswith(".") else " "))
    return "".join(saida)


def ler_html(caminho: Path) -> str:
    sopa = BeautifulSoup(caminho.read_bytes(), "html.parser")
    for tag in sopa(["script", "style", "nav", "footer", "head"]):
        tag.decompose()
    blocos = []
    for tag in sopa.find_all(["h1", "h2", "h3", "p", "li"]):
        prefixo = "#" * int(tag.name[1]) + " " if tag.name[0] == "h" else ""
        blocos.append(prefixo + tag.get_text(" ", strip=True))
    return "\n\n".join(blocos)


LEITORES = {".pdf": ler_pdf, ".html": ler_html, ".md": lambda c: c.read_text(encoding="utf-8")}


class LeitorDocumentos(BaseLoader):
    """Le a pasta documentos/ e o metadados.json de uma raiz (por padrao, a do modulo 5)."""

    def __init__(self, raiz: Path = MODULO_5) -> None:
        self.raiz = raiz

    def lazy_load(self) -> Iterator[Document]:
        """Um Document por arquivo, em ordem alfabetica: texto em page_content, o resto em metadata.

        Por que gerador: `load()` (da classe-mae) faz list(lazy_load()). Com mil PDFs, quem
        quiser processar um por vez nao precisa ter todos na memoria.
        """
        metadados = json.loads((self.raiz / "dados" / "metadados.json").read_text(encoding="utf-8"))
        for caminho in sorted((self.raiz / "documentos").iterdir()):
            if leitor := LEITORES.get(caminho.suffix):
                # metadata e um dict livre: o filtro, o splitter e o retriever leem dele.
                yield Document(leitor(caminho), metadata={"arquivo": caminho.name, **metadados[caminho.name]})
