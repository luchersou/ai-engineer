"""Pergunte aos documentos com o pipeline avancado ou com o agente."""

import argparse
import sys

import anthropic

from .agente import rodar_agente
from .base import Embedder, Reranker, ler_documentos
from .buscador import MODULO_4, MODULO_5, Buscador, Config
from .geracao import fontes_citadas, reformular, responder
from .llm import SemResposta

CONFIGS = {"modulo4": MODULO_4, "modulo5": MODULO_5, "avancado": Config()}


def mostrar_fontes(texto: str, trechos: list) -> None:
    print(f"\n{texto}\n")
    for numero, t in fontes_citadas(texto, trechos).items():
        print(f"  [{numero}] {t.referencia}")


def executar(args) -> None:
    config = Config() if args.agente else CONFIGS[args.config]
    buscador = Buscador(ler_documentos(), config, Embedder(), Reranker() if config.rerank else None)

    if args.so_busca:
        busca = buscador.buscar(args.pergunta, args.k)
        print(f"caminho: {busca.caminho}")
        for i, t in enumerate(busca.trechos, start=1):
            print(f"\n[{i}] {t.referencia}{'  (imagem)' if t.imagem else ''}\n{t.texto}")
        return

    cliente = anthropic.Anthropic()
    if args.agente:
        r = rodar_agente(
            cliente,
            {
                "buscar_documentos": lambda c: [
                    t for t in buscador.buscar(c, args.k).trechos if t.arquivo != "grafo de conhecimento"
                ],
                "consultar_grafo": buscador.no_grafo,
            },
            args.pergunta,
        )
        for tool, consulta in r.buscas:
            print(f"  {tool}: {consulta}", file=sys.stderr)
        mostrar_fontes(r.texto, r.trechos)
        return

    busca = buscador.buscar(args.pergunta, args.k, lambda p: reformular(cliente, p))
    print(f"  busca: {busca.caminho}", file=sys.stderr)
    mostrar_fontes(
        responder(cliente, args.pergunta, busca.trechos, autocritica=not args.sem_autocritica), busca.trechos
    )


def main() -> None:
    sys.stdout.reconfigure(errors="replace")
    sys.stderr.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pergunta")
    parser.add_argument("-k", type=int, default=4)
    parser.add_argument("--so-busca", action="store_true", help="mostra o contexto, sem usar a API")
    parser.add_argument("--config", choices=list(CONFIGS), default="avancado")
    parser.add_argument("--agente", action="store_true", help="o modelo decide o que buscar")
    parser.add_argument("--sem-autocritica", action="store_true")
    args = parser.parse_args()
    try:
        executar(args)
    except NotImplementedError as erro:
        sys.exit(f"Ainda falta implementar: {erro}\nPara usar a busca do modulo 5: --config modulo5 --so-busca")
    except (SemResposta, anthropic.APIError) as erro:
        sys.exit(f"{type(erro).__name__}: {erro}")
    except TypeError as erro:
        if "authentication" not in str(erro):
            raise
        sys.exit("Sem credencial da Anthropic. Rode `ant auth login` ou defina ANTHROPIC_API_KEY.\n"
                 "Sem credencial, use --so-busca.")


if __name__ == "__main__":
    main()
