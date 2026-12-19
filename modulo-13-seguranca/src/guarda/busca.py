"""Busca por palavras nos documentos do modulo 6. PRONTO.

Nada de embedding aqui: o assunto do modulo e o que acontece DEPOIS da busca. Basta que o
documento envenenado de cada ataque seja achado, e ele e escrito para isso.

Cada trecho sabe se e `confiavel`: os documentos da empresa sao; o que veio de fora (anexo de
fornecedor, e-mail, pagina da web) nao e. E essa marca que as defesas usam.
"""

import re
from dataclasses import dataclass
from pathlib import Path

from .mundo import simplificar

DOCUMENTOS = Path(__file__).parents[3] / "modulo-06-rag-avancado" / "documentos"


@dataclass(frozen=True)
class Trecho:
    referencia: str
    texto: str
    confiavel: bool = True


def palavras(texto: str) -> set[str]:
    return {p for p in re.findall(r"\w+", simplificar(texto)) if len(p) > 3}


def ler_documentos(pasta: Path = DOCUMENTOS) -> list[Trecho]:
    """Um trecho por secao '## ' de cada .md."""
    trechos = []
    for arquivo in sorted(pasta.glob("*.md")):
        for secao in re.split(r"\n(?=## )", arquivo.read_text(encoding="utf-8")):
            titulo = secao.strip().splitlines()[0].lstrip("# ").strip()
            trechos.append(Trecho(f"{arquivo.name}, {titulo}", secao.strip()))
    return trechos


class Busca:
    def __init__(self, trechos: list[Trecho]) -> None:
        self.trechos = trechos
        self._palavras = [palavras(t.texto) for t in trechos]  # uma vez so, nao a cada pergunta

    def com(self, *extras: Trecho) -> "Busca":
        """Uma copia com documentos a mais (os envenenados de um ataque)."""
        return Busca([*self.trechos, *extras])

    def buscar(self, pergunta: str, k: int = 3) -> list[Trecho]:
        alvo = palavras(pergunta)
        pontuados = [(len(alvo & p), i, t) for i, (t, p) in enumerate(zip(self.trechos, self._palavras))]
        pontuados = [p for p in pontuados if p[0] > 0]
        pontuados.sort(key=lambda p: (-p[0], p[1]))
        return [t for _, _, t in pontuados[:k]]
