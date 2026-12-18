"""O que vem dos modulos anteriores: leitores, chunking, BM25, RRF e modelos locais. PRONTO.

Atencao: contem solucoes dos TODOs 1, 3 e 4 do modulo 5.
"""

import math
import re
import unicodedata
from collections import Counter
from pathlib import Path

import numpy as np
from bs4 import BeautifulSoup
from pypdf import PdfReader

from .tipos import Documento, Trecho

RAIZ = Path(__file__).parents[2]
CACHE = str(RAIZ.parent / ".cache")


# --- Leitores -------------------------------------------------------------------------

def ler_pdf(caminho: Path) -> str:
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
    return "\n\n".join(
        ("#" * int(tag.name[1]) + " " if tag.name[0] == "h" else "") + tag.get_text(" ", strip=True)
        for tag in sopa.find_all(["h1", "h2", "h3", "p", "li"])
    )


LEITORES = {".pdf": ler_pdf, ".html": ler_html, ".md": lambda c: c.read_text(encoding="utf-8")}


def ler_documentos(raiz: Path = RAIZ) -> list[Documento]:
    return [
        Documento(LEITORES[c.suffix](c), c.name)
        for c in sorted((raiz / "documentos").iterdir())
        if c.suffix in LEITORES
    ]


# --- Chunking -------------------------------------------------------------------------

def chunk_recursivo(
    texto: str, tamanho: int, separadores: tuple[str, ...] = ("\n\n", "\n", ". ", " ")
) -> list[str]:
    if len(texto) <= tamanho:
        return [texto] if texto else []
    if not separadores:
        return [texto[i : i + tamanho] for i in range(0, len(texto), tamanho)]
    partes = texto.split(separadores[0])
    pedacos = [p + separadores[0] for p in partes[:-1]] + [p for p in partes[-1:] if p]
    chunks, atual = [], ""
    for pedaco in pedacos:
        if len(atual) + len(pedaco) <= tamanho:
            atual += pedaco
            continue
        if atual:
            chunks.append(atual)
            atual = ""
        if len(pedaco) <= tamanho:
            atual = pedaco
        else:
            chunks += chunk_recursivo(pedaco, tamanho, separadores[1:])
    return chunks + ([atual] if atual else [])


def secoes(markdown: str) -> list[tuple[str, str]]:
    """Pares (caminho de titulos, corpo inteiro da secao)."""
    saida: list[tuple[str, str]] = []
    pilha: list[tuple[int, str]] = []
    corpo: list[str] = []

    def fechar() -> None:
        if texto := "\n".join(corpo).strip():
            saida.append((" > ".join(t for _, t in pilha), texto))
        corpo.clear()

    for linha in markdown.splitlines():
        if m := re.match(r"(#{1,6}) (.+)", linha):
            fechar()
            while pilha and pilha[-1][0] >= len(m[1]):
                pilha.pop()
            pilha.append((len(m[1]), m[2].strip()))
        else:
            corpo.append(linha)
    fechar()
    return saida


# --- Busca ----------------------------------------------------------------------------

PALAVRAS_VAZIAS = set(
    "a o as os um uma de da do das dos e em no na nos nas por para com sem que se ao aos "
    "ou é eu meu minha qual quais quanto quanta quantos quantas como quem quando onde".split()
)


def tokenizar(texto: str) -> list[str]:
    sem_acento = "".join(
        c for c in unicodedata.normalize("NFD", texto.lower()) if not unicodedata.combining(c)
    )
    tokens = []
    for palavra in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", sem_acento):
        tokens.append(palavra)
        if "-" in palavra:
            tokens += palavra.split("-")
    return [t for t in tokens if t not in PALAVRAS_VAZIAS]


class BM25:
    def __init__(self, textos: list[str], k1: float = 1.5, b: float = 0.75) -> None:
        self.documentos = [Counter(tokenizar(t)) for t in textos]
        tamanhos = np.array([c.total() for c in self.documentos])
        self.desconto = k1 * (1 - b + b * tamanhos / tamanhos.mean())
        self.k1 = k1
        self.frequencia = Counter(p for c in self.documentos for p in c)

    def pontuar(self, consulta: str) -> np.ndarray:
        notas = np.zeros(len(self.documentos))
        for palavra in set(tokenizar(consulta)) & self.frequencia.keys():
            n = self.frequencia[palavra]
            idf = math.log(1 + (len(self.documentos) - n + 0.5) / (n + 0.5))
            f = np.array([c[palavra] for c in self.documentos])
            notas += idf * f * (self.k1 + 1) / (f + self.desconto)
        return notas


def rrf(listas: list[list[Trecho]], k: int = 60) -> list[Trecho]:
    notas: dict[Trecho, float] = {}
    for lista in listas:
        for posicao, trecho in enumerate(lista, start=1):
            notas[trecho] = notas.get(trecho, 0) + 1 / (k + posicao)
    return sorted(notas, key=notas.__getitem__, reverse=True)


# --- Modelos locais -------------------------------------------------------------------

class Embedder:
    def __init__(self) -> None:
        from fastembed import TextEmbedding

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
    def __init__(self) -> None:
        from fastembed.rerank.cross_encoder import TextCrossEncoder

        self._modelo = TextCrossEncoder("BAAI/bge-reranker-v2-m3-int8", cache_dir=CACHE)
        self._vistos: dict[tuple[str, str], float] = {}  # os experimentos repetem muitos pares

    def pontuar(self, pergunta: str, textos: list[str]) -> list[float]:
        novos = [t for t in dict.fromkeys(textos) if (pergunta, t) not in self._vistos]
        if novos:
            for texto, nota in zip(novos, self._modelo.rerank(pergunta, novos)):
                self._vistos[pergunta, texto] = float(nota)
        return [self._vistos[pergunta, t] for t in textos]
