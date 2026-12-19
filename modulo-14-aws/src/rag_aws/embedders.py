"""Os embedders que nao sao do Bedrock. PRONTO.

  palavras   "hashing trick": cada palavra cai numa das 512 posicoes do vetor. So numpy, roda em
             qualquer lugar (inclusive na Lambda) e nao custa nada. E fraco: "prazo" e "tempo" nao
             tem nada a ver para ele. Serve para subir a stack na AWS sem pagar o Bedrock.
  local      o do modulo 6 (fastembed, multilingue). Bom e gratis, mas pesado demais para a Lambda
             em zip. Serve para rodar tudo na sua maquina.
  titan      o do Bedrock (bedrock.py). Bom, roda em qualquer lugar, e cobra por token.

O indice guarda o nome do embedder que o gerou: busca com embedder diferente devolve lixo, e o
handler recusa subir assim.
"""

import re
import unicodedata
import zlib

import numpy as np

DIMENSOES = 512


def _palavras(texto: str) -> list[str]:
    sem = unicodedata.normalize("NFKD", texto)
    sem = "".join(c for c in sem if not unicodedata.combining(c)).casefold()
    return [p for p in re.findall(r"\w+", sem) if len(p) > 2]


class EmbedderPalavras:
    nome = f"palavras/{DIMENSOES}"

    def consulta(self, texto: str) -> np.ndarray:
        v = np.zeros(DIMENSOES, dtype=np.float32)
        for p in _palavras(texto):
            v[zlib.crc32(p.encode()) % DIMENSOES] += 1.0  # crc32: o mesmo numero em qualquer maquina
        norma = np.linalg.norm(v)
        return v / norma if norma else v

    def documentos(self, textos: list[str]) -> np.ndarray:
        return np.stack([self.consulta(t) for t in textos])


class EmbedderLocal:
    nome = "paraphrase-multilingual-MiniLM-L12-v2"

    def __init__(self) -> None:
        from rag.base import Embedder  # modulo 6; so existe no ambiente de desenvolvimento

        self._e = Embedder()

    def consulta(self, texto: str) -> np.ndarray:
        return self._e.consulta(texto).astype(np.float32)

    def documentos(self, textos: list[str]) -> np.ndarray:
        return self._e.documentos(textos).astype(np.float32)


def criar_embedder(nome: str, bedrock=None):
    if nome == "palavras":
        return EmbedderPalavras()
    if nome == "local":
        return EmbedderLocal()
    if nome == "titan":
        from .bedrock import EmbedderTitan

        return EmbedderTitan(bedrock)
    raise ValueError(f"embedder desconhecido: {nome} (use palavras, local ou titan)")
