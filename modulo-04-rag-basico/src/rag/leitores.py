"""Etapa 1, ingestao: arquivo vira texto. PRONTO.

O resto do pipeline nunca sera melhor que o texto que sai daqui. Quando um RAG vai mal,
comece imprimindo o resultado do leitor: `uv run rag ler documentos`.
"""

import sys
from collections.abc import Callable
from pathlib import Path

from bs4 import BeautifulSoup
from pypdf import PdfReader

from .tipos import Pagina


def ler_pdf(caminho: Path) -> list[Pagina]:
    """PDF guarda letras em posicoes, nao paragrafos: o texto volta com uma quebra por
    linha visual, e os titulos se misturam ao corpo."""
    paginas = []
    for numero, pagina in enumerate(PdfReader(caminho).pages, start=1):
        texto = pagina.extract_text()
        if not texto.strip():
            # Provavel digitalizacao: e uma foto, precisaria de OCR.
            print(f"aviso: {caminho.name}, p. {numero} sem texto; pulada", file=sys.stderr)
            continue
        paginas.append(Pagina(texto, caminho.name, numero))
    return paginas


def ler_markdown(caminho: Path) -> list[Pagina]:
    return [Pagina(caminho.read_text(encoding="utf-8"), caminho.name)]


def ler_html(caminho: Path) -> list[Pagina]:
    sopa = BeautifulSoup(caminho.read_bytes(), "html.parser")
    # Menu e rodape se repetem em todas as paginas de um site e so atrapalham a busca.
    for tag in sopa(["script", "style", "nav", "footer", "head"]):
        tag.decompose()
    return [Pagina(sopa.get_text("\n\n", strip=True), caminho.name)]


LEITORES: dict[str, Callable[[Path], list[Pagina]]] = {
    ".pdf": ler_pdf, ".md": ler_markdown, ".html": ler_html,
}


def ler_pasta(pasta: Path) -> list[Pagina]:
    paginas = []
    for caminho in sorted(pasta.iterdir()):
        if leitor := LEITORES.get(caminho.suffix.lower()):
            paginas += leitor(caminho)
    return paginas
