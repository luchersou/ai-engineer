"""Arquivo vira Markdown com titulos, mais metadados. PRONTO.

Diferenca para o modulo 4: la o leitor jogava fora a estrutura. Aqui ela e recuperada,
porque o chunking por estrutura depende dela.
"""

import json
import re
from pathlib import Path

from bs4 import BeautifulSoup
from pypdf import PdfReader

from .tipos import Documento

RAIZ = Path(__file__).parents[2]


def ler_pdf(caminho: Path) -> str:
    """PDF nao marca titulos. Aqui eles seguem um padrao ("3. Hospedagem"), entao uma regra
    simples resolve. Em PDFs variados isso nao basta: seria preciso um leitor de layout."""
    linhas = [
        linha.strip()
        for pagina in PdfReader(caminho).pages  # juntar as paginas conserta frases partidas
        for linha in pagina.extract_text().splitlines()
        if linha.strip()
    ]
    saida = [f"# {linhas[0]}\n\n"]
    for linha in linhas[1:]:
        if re.fullmatch(r"\d+\. .{1,50}[^.]", linha):
            saida.append(f"\n\n## {linha}\n\n")
        else:
            # Linha que termina em ponto provavelmente fecha um paragrafo.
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


def ler_documentos(raiz: Path = RAIZ) -> list[Documento]:
    metadados = json.loads((raiz / "dados" / "metadados.json").read_text(encoding="utf-8"))
    return [
        Documento(LEITORES[caminho.suffix](caminho), caminho.name, **metadados[caminho.name])
        for caminho in sorted((raiz / "documentos").iterdir())
        if caminho.suffix in LEITORES
    ]
