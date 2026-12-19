"""Monta o indice a partir dos documentos do modulo 6 e salva (no disco ou no S3). PRONTO.

    uv run indexar                                      palavras -> estado/indice-palavras.npz
    uv run indexar --embedder local                     fastembed -> estado/indice-local.npz
    uv run indexar --embedder titan --destino s3://BUCKET/indice/rag.npz    (cobra o Titan)

O indice e montado FORA da Lambda, uma vez, e so lido por ela. Indexar dentro da Lambda (a cada
cold start) seria pagar os embeddings de novo a cada container.
"""

import argparse
import re
from pathlib import Path

DOCUMENTOS = Path(__file__).parents[3] / "modulo-06-rag-avancado" / "documentos"


def trechos(pasta: Path = DOCUMENTOS) -> list[tuple[str, str]]:
    """Um trecho por secao '## ' de cada .md: (referencia, texto)."""
    saida = []
    for arquivo in sorted(pasta.glob("*.md")):
        for secao in re.split(r"\n(?=## )", arquivo.read_text(encoding="utf-8")):
            linhas = secao.strip().splitlines()
            if not any(l.strip() and not l.startswith("#") for l in linhas):
                continue  # so titulo: nada para responder
            saida.append((f"{arquivo.name}, {linhas[0].lstrip('# ').strip()}", secao.strip()))
    return saida


def main() -> None:
    import boto3

    from .embedders import criar_embedder
    from .indice import Indice, salvar

    args = argparse.ArgumentParser()
    args.add_argument("--embedder", default="palavras", choices=["palavras", "local", "titan"])
    args.add_argument("--destino", help="caminho local ou s3://bucket/chave")
    a = args.parse_args()
    destino = a.destino or f"estado/indice-{a.embedder}.npz"

    embedder = criar_embedder(a.embedder, boto3.client("bedrock-runtime") if a.embedder == "titan" else None)
    lista = trechos()
    vetores = embedder.documentos([texto for _, texto in lista])
    indice = Indice([r for r, _ in lista], [t for _, t in lista], vetores, embedder.nome)
    salvar(indice, destino, boto3.client("s3") if destino.startswith("s3://") else None)
    print(f"{len(lista)} trechos, {vetores.shape[1]} dimensoes, {len(indice.para_bytes()) / 1024:.0f} KB -> {destino}")
