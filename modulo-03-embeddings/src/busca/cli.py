"""CLI de busca semantica nos textos de dados/textos.json."""

import argparse
import json
import sys
from pathlib import Path

import psycopg

from . import banco
from .embedders import EMBEDDERS
from .memoria import Achado, IndiceMemoria

TEXTOS = Path(__file__).parents[2] / "dados" / "textos.json"


def carregar_textos() -> list[str]:
    return json.loads(TEXTOS.read_text(encoding="utf-8"))


def indexar(modelo: str) -> None:
    embedder = EMBEDDERS[modelo]()
    textos = carregar_textos()
    with banco.conectar() as conn:
        banco.recriar_tabela(conn, f"textos_{modelo}", embedder.dimensoes)
        banco.inserir(conn, f"textos_{modelo}", textos, embedder.documentos(textos))
    print(f"{len(textos)} textos indexados na tabela textos_{modelo}.")


def buscar(pergunta: str, modelo: str, onde: str, k: int) -> list[Achado]:
    embedder = EMBEDDERS[modelo]()
    consulta = embedder.consulta(pergunta)  # o MESMO modelo usado nos documentos
    if onde == "pgvector":
        with banco.conectar() as conn:
            return banco.buscar(conn, f"textos_{modelo}", consulta, k)
    textos = carregar_textos()
    return IndiceMemoria(textos, embedder.documentos(textos)).buscar(consulta, k)


def main() -> None:
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    comandos = parser.add_subparsers(dest="comando", required=True)

    p = comandos.add_parser("indexar", help="grava os textos no Postgres")
    p.add_argument("--modelo", choices=list(EMBEDDERS), default="local")

    p = comandos.add_parser("buscar", help="procura por significado")
    p.add_argument("pergunta")
    p.add_argument("--modelo", choices=list(EMBEDDERS), default="local")
    p.add_argument("--onde", choices=["memoria", "pgvector"], default="memoria")
    p.add_argument("-k", type=int, default=3)
    args = parser.parse_args()

    try:
        if args.comando == "indexar":
            indexar(args.modelo)
        else:
            for a in buscar(args.pergunta, args.modelo, args.onde, args.k):
                print(f"{a.similaridade:6.3f}  {a.texto}")
    except NotImplementedError as erro:
        sys.exit(f"Ainda falta implementar: {erro}")
    except psycopg.OperationalError as erro:
        sys.exit(f"Sem conexao com o Postgres. Rode `docker compose up -d --wait`.\n{erro}")
    except psycopg.errors.UndefinedTable:
        sys.exit(f"Tabela nao existe. Rode antes: uv run busca indexar --modelo {args.modelo}")


if __name__ == "__main__":
    main()
