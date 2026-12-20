"""Modelos de brinquedo: os testes nao baixam o MiniLM (470 MB) nem esperam minutos de CPU."""

import re
import zlib

import numpy as np
import torch
from rag.tipos import Trecho
from torch import nn

from ajuste.corpus import Pergunta


def trecho(texto: str, arquivo: str = "a.md", secao: str = "") -> Trecho:
    return Trecho(texto, arquivo, secao)


def pergunta(texto: str, *evidencias: str, arquivo: str | None = None, id: str = "p1") -> Pergunta:
    return Pergunta(id, texto, evidencias, arquivo)


class ModeloFalso(nn.Module):
    """Imita um SentenceTransformer: media de embeddings de palavras (hash), treinavel."""

    def __init__(self, dimensao: int = 16, palavras: int = 512) -> None:
        super().__init__()
        torch.manual_seed(0)
        self.palavras = palavras
        self.tabela = nn.EmbeddingBag(palavras, dimensao, mode="mean")

    def _ids(self, texto: str) -> list[int]:
        return [zlib.crc32(p.encode()) % self.palavras for p in re.findall(r"\w+", texto.lower())] or [0]

    def preprocess(self, textos: list[str]) -> dict:
        ids = [self._ids(t) for t in textos]
        offsets = torch.tensor([0] + [len(i) for i in ids[:-1]]).cumsum(0)
        return {"ids": torch.tensor([x for i in ids for x in i]), "offsets": offsets}

    def forward(self, entrada: dict) -> dict:
        return {"sentence_embedding": self.tabela(entrada["ids"], entrada["offsets"])}

    def encode(self, textos: list[str], normalize_embeddings: bool = False) -> np.ndarray:
        with torch.no_grad():
            v = self(self.preprocess(textos))["sentence_embedding"].numpy()
        return v / np.linalg.norm(v, axis=-1, keepdims=True) if normalize_embeddings else v


class Atencao(nn.Module):
    def __init__(self, d: int) -> None:
        super().__init__()
        self.query, self.key, self.value = nn.Linear(d, d), nn.Linear(d, d), nn.Linear(d, d)
        self.query_extra = nn.Linear(d, d)  # termina em "extra", nao em "query"


class Camada(nn.Module):
    def __init__(self, d: int) -> None:
        super().__init__()
        self.attention = nn.Module()
        self.attention.self = Atencao(d)
        self.saida = nn.Linear(d, d)


class MiniBert(nn.Module):
    """Os mesmos nomes de camada do BERT, em miniatura: encoder.layer.N.attention.self.query."""

    def __init__(self, d: int = 8, camadas: int = 2) -> None:
        super().__init__()
        torch.manual_seed(0)
        self.encoder = nn.Module()
        self.encoder.layer = nn.ModuleList(Camada(d) for _ in range(camadas))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        for c in self.encoder.layer:
            a = c.attention.self
            x = c.saida(torch.tanh(a.query(x) + a.key(x) + a.value(x) + a.query_extra(x)))
        return x
