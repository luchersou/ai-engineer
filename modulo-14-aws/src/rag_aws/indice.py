"""O indice vetorial: um arquivo .npz, no disco ou no S3. TODO 3 (carregar, com cache).

Por que nao OpenSearch ou RDS com pgvector? Custam por hora, ligados ou nao: o OpenSearch
Serverless tem um minimo de algumas centenas de dolares por mes, o RDS menor algumas dezenas.
Para uns poucos milhares de trechos, uma matriz numpy na memoria da Lambda busca em milissegundos
e custa o armazenamento do arquivo no S3 (centavos). O README compara as opcoes.
"""

import io
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass(frozen=True)
class Indice:
    referencias: list[str]
    textos: list[str]
    vetores: np.ndarray  # (n, d), normalizados
    embedder: str        # quem gerou os vetores: a pergunta tem que usar o MESMO

    def buscar(self, vetor: np.ndarray, k: int = 4) -> list[tuple[str, str, float]]:
        """PRONTO. Os k trechos mais parecidos: (referencia, texto, nota)."""
        notas = self.vetores @ vetor
        melhores = np.argsort(-notas)[:k]
        return [(self.referencias[i], self.textos[i], float(notas[i])) for i in melhores]

    def para_bytes(self) -> bytes:
        """PRONTO."""
        buf = io.BytesIO()
        meta = json.dumps({"referencias": self.referencias, "textos": self.textos, "embedder": self.embedder})
        np.savez_compressed(buf, vetores=self.vetores.astype(np.float32), meta=np.array(meta))
        return buf.getvalue()

    @staticmethod
    def de_bytes(dados: bytes) -> "Indice":
        """PRONTO."""
        npz = np.load(io.BytesIO(dados))
        meta = json.loads(str(npz["meta"]))
        return Indice(meta["referencias"], meta["textos"], npz["vetores"], meta["embedder"])


def separar_uri(uri: str) -> tuple[str, str]:
    """PRONTO. "s3://bucket/indice/rag.npz" -> ("bucket", "indice/rag.npz")."""
    bucket, _, chave = uri.removeprefix("s3://").partition("/")
    return bucket, chave


def salvar(indice: Indice, uri: str, s3=None) -> None:
    """PRONTO."""
    if uri.startswith("s3://"):
        bucket, chave = separar_uri(uri)
        s3.put_object(Bucket=bucket, Key=chave, Body=indice.para_bytes())
    else:
        Path(uri).parent.mkdir(parents=True, exist_ok=True)
        Path(uri).write_bytes(indice.para_bytes())


_CACHE: dict[str, Indice] = {}


def carregar(uri: str, s3=None) -> Indice:
    """TODO 3: le o indice de `uri` (s3://bucket/chave ou caminho local), uma vez por container.

      - Se `uri` ja esta em _CACHE, devolva de la, sem tocar no S3.
      - s3://...: s3.get_object(Bucket=..., Key=...)["Body"].read() (use separar_uri).
        Caminho local: Path(uri).read_bytes().
      - Indice.de_bytes(...), guarde em _CACHE[uri] e devolva.

    Por que o cache: a Lambda reaproveita o mesmo processo ("container quente") entre requisicoes.
    O que fica em variavel global sobrevive de uma requisicao para a outra. So a primeira de cada
    container (o "cold start") paga o download. O preco: um indice novo no S3 so e visto por
    containers novos (ou depois de um novo deploy, que troca todos).
    """
    raise NotImplementedError("TODO 3: carregar o indice com cache")
