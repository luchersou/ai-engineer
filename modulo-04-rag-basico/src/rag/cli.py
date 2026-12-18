"""Chat com seus documentos."""

import argparse
import sys
from pathlib import Path

import anthropic
import psycopg

from . import armazem
from .chunking import CHUNKERS, criar_trechos
from .embedder import Embedder
from .geracao import K, Resposta, SemResposta, responder
from .leitores import ler_pasta


def mostrar(r: Resposta) -> None:
    print(f"\n{r.texto}\n")
    for numero, trecho in r.fontes.items():
        print(f"  [{numero}] {trecho.referencia}")
    if r.citacoes_invalidas:
        print(f"  ATENCAO: o modelo citou fontes que nao existem: {r.citacoes_invalidas}")
    print(f"  ({r.tokens_entrada} tokens de entrada, {r.tokens_saida} de saida)", file=sys.stderr)


def comando_ler(args) -> None:
    for p in ler_pasta(args.pasta):
        print(f"\n===== {p.arquivo} {'' if p.numero is None else f'p. {p.numero}'} =====\n{p.texto}")


def comando_indexar(args) -> None:
    trechos = criar_trechos(ler_pasta(args.pasta), CHUNKERS[args.chunker])
    if not trechos:
        sys.exit(f"Nenhum .pdf, .md ou .html com texto em {args.pasta}")
    vetores = Embedder().documentos([t.texto for t in trechos])
    with armazem.conectar() as conn:
        armazem.indexar(conn, trechos, vetores)
    print(f"{len(trechos)} trechos indexados (chunker: {args.chunker}).")


def comando_perguntar(args) -> None:
    embedder = Embedder()
    with armazem.conectar() as conn:
        def buscar(pergunta: str, k: int):
            return armazem.buscar(conn, embedder.consulta(pergunta), k)

        if args.so_busca:
            if not args.pergunta:
                sys.exit("--so-busca precisa de uma pergunta")
            for i, t in enumerate(buscar(args.pergunta, args.k), start=1):
                print(f"\n[{i}] {t.similaridade:.3f}  {t.referencia}  ({len(t.texto)} caracteres)\n{t.texto}")
            return

        cliente = anthropic.Anthropic()
        if args.pergunta:
            mostrar(responder(cliente, buscar, args.pergunta, args.k))
            return
        print("Pergunte sobre os documentos. Linha vazia sai. Cada pergunta e independente.")
        while pergunta := input("\n> ").strip():
            mostrar(responder(cliente, buscar, pergunta, args.k))


def main() -> None:
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    comandos = parser.add_subparsers(required=True)

    p = comandos.add_parser("ler", help="mostra o texto que os leitores extraem")
    p.add_argument("pasta", type=Path)
    p.set_defaults(funcao=comando_ler)

    p = comandos.add_parser("indexar", help="le, corta, gera embeddings e grava")
    p.add_argument("pasta", type=Path)
    p.add_argument("--chunker", choices=list(CHUNKERS), default="recursivo")
    p.set_defaults(funcao=comando_indexar)

    p = comandos.add_parser("perguntar", help="sem pergunta, abre o chat")
    p.add_argument("pergunta", nargs="?")
    p.add_argument("-k", type=int, default=K, help="quantos trechos buscar")
    p.add_argument("--so-busca", action="store_true", help="mostra os trechos e nao chama o modelo")
    p.set_defaults(funcao=comando_perguntar)
    args = parser.parse_args()

    if hasattr(args, "pasta") and not args.pasta.is_dir():
        parser.error(f"nao e uma pasta: {args.pasta}")
    try:
        args.funcao(args)
    except (EOFError, KeyboardInterrupt):
        pass
    except NotImplementedError as erro:
        sys.exit(f"Ainda falta implementar: {erro}")
    except psycopg.OperationalError as erro:
        sys.exit(f"Sem conexao com o Postgres. Rode `docker compose up -d --wait`.\n{erro}")
    except psycopg.errors.UndefinedTable:
        sys.exit("Nada indexado ainda. Rode: uv run rag indexar documentos")
    except (SemResposta, anthropic.APIError) as erro:
        sys.exit(f"{type(erro).__name__}: {erro}")
    except TypeError as erro:
        if "authentication" not in str(erro):
            raise
        sys.exit("Sem credencial da Anthropic. Rode `ant auth login` ou defina ANTHROPIC_API_KEY.\n"
                 "Sem credencial, use --so-busca.")


if __name__ == "__main__":
    main()
