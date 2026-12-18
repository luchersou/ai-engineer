"""Chat com os documentos, com busca melhorada."""

import argparse
import sys
from dataclasses import replace

import anthropic

from .buscador import BASELINE, Buscador, Config
from .consulta import buscar_com_variacoes, gerar_variacoes, hyde, reescrever
from .leitores import ler_documentos
from .llm import SemResposta, responder
from .modelos import Embedder, Reranker
from .tipos import Trecho


def recuperar(buscador: Buscador, cliente, pergunta: str, args) -> list[Trecho]:
    """Busca com a tecnica de consulta escolhida."""
    if args.consulta == "direta":
        return buscador.buscar(pergunta, args.k, args.area)

    def buscar(texto: str, k: int) -> list[Trecho]:
        return buscador.candidatos(texto, k, args.area)

    extras = gerar_variacoes(cliente, pergunta) if args.consulta == "multi" else [hyde(cliente, pergunta)]
    for e in extras:
        print(f"  busca extra: {e}", file=sys.stderr)
    n = max(args.k, buscador.config.candidatos)
    return buscador.finalizar(pergunta, buscar_com_variacoes(buscar, pergunta, extras, n), args.k)


def executar(args) -> None:
    config = BASELINE if args.baseline else Config()
    if args.antigos:
        config = replace(config, so_vigentes=False)
    if args.sem_rerank:
        config = replace(config, rerank=False)
    reranker = Reranker() if config.rerank else None
    buscador = Buscador(ler_documentos(), config, Embedder(), reranker)

    # So cria o cliente se for usar: --so-busca direta funciona sem credencial.
    usa_llm = not args.so_busca or args.consulta != "direta"
    cliente = anthropic.Anthropic() if usa_llm else None

    historico: list[tuple[str, str]] = []
    if not args.pergunta:
        print("Pergunte sobre os documentos. Linha vazia sai.")
    while pergunta := args.pergunta or input("\n> ").strip():
        if cliente and historico:
            reescrita = reescrever(cliente, historico, pergunta)
            if reescrita != pergunta:
                print(f"  entendi: {reescrita}", file=sys.stderr)
            pergunta = reescrita
        trechos = recuperar(buscador, cliente, pergunta, args)
        if args.so_busca:
            for i, t in enumerate(trechos, start=1):
                print(f"\n[{i}] {t.referencia}{'' if t.vigente else '  (REVOGADO)'}\n{t.texto}")
        else:
            r = responder(cliente, pergunta, trechos)
            historico.append((pergunta, r.texto))
            print(f"\n{r.texto}\n")
            for numero, t in r.fontes.items():
                print(f"  [{numero}] {t.referencia}")
            if r.citacoes_invalidas:
                print(f"  ATENCAO: o modelo citou fontes que nao existem: {r.citacoes_invalidas}")
        if args.pergunta:
            return


def main() -> None:
    sys.stdout.reconfigure(errors="replace")
    sys.stderr.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pergunta", nargs="?", help="sem pergunta, abre o chat")
    parser.add_argument("-k", type=int, default=4, help="quantos trechos usar")
    parser.add_argument("--so-busca", action="store_true", help="mostra os trechos, sem gerar resposta")
    parser.add_argument("--baseline", action="store_true", help="busca como no modulo 4")
    parser.add_argument("--sem-rerank", action="store_true", help="mais rapido, menos preciso")
    parser.add_argument("--antigos", action="store_true", help="inclui documentos revogados")
    parser.add_argument("--area", choices=["viagens", "rh", "ti", "operacao"])
    parser.add_argument("--consulta", choices=["direta", "multi", "hyde"], default="direta")
    args = parser.parse_args()
    try:
        executar(args)
    except (EOFError, KeyboardInterrupt):
        pass
    except NotImplementedError as erro:
        sys.exit(f"Ainda falta implementar: {erro}\nPara usar a busca do modulo 4: --baseline")
    except (SemResposta, anthropic.APIError) as erro:
        sys.exit(f"{type(erro).__name__}: {erro}")
    except TypeError as erro:
        if "authentication" not in str(erro):
            raise
        sys.exit("Sem credencial da Anthropic. Rode `ant auth login` ou defina ANTHROPIC_API_KEY.\n"
                 "Sem credencial, use --so-busca.")


if __name__ == "__main__":
    main()
