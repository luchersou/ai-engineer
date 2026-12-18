"""Chat com os documentos do modulo 5, agora com LangChain."""

import argparse
import sys
from dataclasses import replace

from .busca import BASELINE, Config, com_rerank, cortar, indexar, montar_buscador


def _mostrar(extras: list[str]) -> list[str]:
    for e in extras:
        print(f"  busca extra: {e}", file=sys.stderr)
    return extras


def executar(args) -> None:
    from langchain_core.messages import AIMessage, HumanMessage

    from .cadeia import citadas, montar_cadeia
    from .consulta import cadeia_hyde, cadeia_reescrita, cadeia_variacoes, montar_multi_query
    from .leitores import LeitorDocumentos
    from .modelos import CrossEncoder, EmbeddingsLocais, Reordenador

    config = BASELINE if args.baseline else Config()
    if args.antigos:
        config = replace(config, so_vigentes=False)
    if args.sem_rerank:
        config = replace(config, rerank=False)

    trechos = cortar(LeitorDocumentos().load(), config)
    loja = indexar(trechos, EmbeddingsLocais())
    reranker = Reordenador(pontuar=CrossEncoder().pontuar) if config.rerank else None

    usa_llm = not args.so_busca or args.consulta != "direta"
    llm = None
    if usa_llm:
        from .llm import criar_llm

        llm = criar_llm()

    if args.consulta == "direta":
        buscador = montar_buscador(trechos, loja, config, reranker, args.k, args.area)
    else:
        # Multi-query e HyDE agem na etapa rapida; o reranker vem depois, com a pergunta original.
        n = max(args.k, config.candidatos)
        candidatos = montar_buscador(trechos, loja, replace(config, rerank=False), None, n, args.area)
        gerar = cadeia_variacoes(llm) if args.consulta == "multi" else cadeia_hyde(llm)
        multi = montar_multi_query(candidatos, gerar | _mostrar, n)
        buscador = com_rerank(multi, reranker, args.k) if config.rerank else multi | (lambda ds: ds[: args.k])

    cadeia = None if args.so_busca else montar_cadeia(buscador, llm)
    reescrever = cadeia_reescrita(llm) if llm else None
    historico: list = []

    if not args.pergunta:
        print("Pergunte sobre os documentos. Linha vazia sai.")
    while pergunta := args.pergunta or input("\n> ").strip():
        if reescrever and historico:
            reescrita = reescrever.invoke({"historico": historico[-6:], "pergunta": pergunta}).strip()
            if reescrita != pergunta:
                print(f"  entendi: {reescrita}", file=sys.stderr)
            pergunta = reescrita
        if args.so_busca:
            for i, d in enumerate(buscador.invoke(pergunta), start=1):
                revogado = "" if d.metadata["vigente"] else "  (REVOGADO)"
                print(f"\n[{i}] {d.metadata['arquivo']}{revogado}\n{d.page_content}")
        else:
            r = cadeia.invoke({"pergunta": pergunta})
            historico += [HumanMessage(pergunta), AIMessage(r["resposta"])]
            print(f"\n{r['resposta']}\n")
            for numero, d in citadas(r["resposta"], r["fontes"]).items():
                print(f"  [{numero}] {d.metadata['arquivo']}, {d.metadata.get('secao', '')}")
        if args.pergunta:
            return


def main() -> None:
    sys.stdout.reconfigure(errors="replace")
    sys.stderr.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pergunta", nargs="?", help="sem pergunta, abre o chat")
    parser.add_argument("-k", type=int, default=4)
    parser.add_argument("--so-busca", action="store_true", help="mostra os trechos, sem gerar resposta")
    parser.add_argument("--baseline", action="store_true", help="busca como no modulo 4")
    parser.add_argument("--sem-rerank", action="store_true")
    parser.add_argument("--antigos", action="store_true", help="inclui documentos revogados")
    parser.add_argument("--area", choices=["viagens", "rh", "ti", "operacao"])
    parser.add_argument("--consulta", choices=["direta", "multi", "hyde"], default="direta")
    args = parser.parse_args()
    try:
        executar(args)
    except (EOFError, KeyboardInterrupt):
        pass
    except NotImplementedError as erro:
        sys.exit(f"Ainda falta implementar: {erro}")
    except TypeError as erro:
        if "authentication" not in str(erro):
            raise
        sys.exit("Sem credencial da Anthropic. Rode `ant auth login` ou defina ANTHROPIC_API_KEY.\n"
                 "Sem credencial, use --so-busca.")
    except Exception as erro:
        import anthropic

        if isinstance(erro, anthropic.APIError):
            sys.exit(f"{type(erro).__name__}: {erro}")
        raise


if __name__ == "__main__":
    main()
