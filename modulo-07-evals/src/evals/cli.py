"""Evals do RAG dos modulos 4 a 6.

  busca     metricas de busca, sem chave           (recall, MRR, nDCG, precisao, abstencao)
  ci        busca + comparacao com o baseline      (sai com erro se piorou)
  gerar     gera e grava as respostas, com chave
  julgar    da nota as respostas gravadas, com chave (correcao, fidelidade, relevancia)
  pareado   compara as respostas de duas configs, com chave
  calibrar  confere o juiz contra rotulos humanos, com chave
"""

import argparse
import json
import sys

from .golden import DADOS, GOLDEN, INFORMAL, RESULTADOS, amostrar, carregar_golden


def _salvar(nome: str, dados) -> None:
    RESULTADOS.mkdir(exist_ok=True)
    (RESULTADOS / nome).write_text(json.dumps(dados, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"\ngravado em resultados/{nome}")


def _ler(nome: str):
    caminho = RESULTADOS / nome
    if not caminho.exists():
        sys.exit(f"Falta resultados/{nome}. Rode antes o comando que gera esse arquivo.")
    return json.loads(caminho.read_text(encoding="utf-8"))


def _fmt(v, metrica: str) -> str:
    if v is None:
        return "-"
    if metrica in ("caracteres", "tokens_entrada", "tokens_saida"):
        return f"{v:.0f}"
    if metrica in ("chamadas", "segundos"):
        return f"{v:.1f}"
    return f"{v:.2f}"


def _tabela(linhas: dict[str, dict], metricas: tuple[str, ...], titulo: str) -> None:
    largura = max(12, *(len(m) for m in metricas))
    print(f"\n{titulo:<16}" + "".join(f"{m:>{largura + 1}}" for m in metricas))
    for nome, valores in linhas.items():
        print(f"{nome:<16}" + "".join(f"{_fmt(valores.get(m), m):>{largura + 1}}" for m in metricas))


# --- Comandos -------------------------------------------------------------------------------

def _busca_por_config(nomes: list[str], casos) -> dict:
    from rag.base import Embedder, Reranker, ler_documentos
    from rag.buscador import Buscador

    from .executar import CONFIGS, avaliar_busca

    documentos, embedder, reranker = ler_documentos(), Embedder(), Reranker()
    resultados = {}
    for nome in nomes:
        config = CONFIGS[nome]
        resultados[nome] = avaliar_busca(Buscador(documentos, config, embedder, reranker), casos)
        print(f"{nome}: ok", flush=True)
    return resultados


def cmd_busca(args) -> dict:
    from .executar import METRICAS_BUSCA

    informal = getattr(args, "informal", False)  # `ci` compara sempre com o golden principal
    casos = carregar_golden(INFORMAL if informal else GOLDEN)
    resultados = _busca_por_config(args.configs, casos)
    _tabela({n: r["resumo"]["geral"] for n, r in resultados.items()}, METRICAS_BUSCA, "geral")
    tipos = [t for t in next(iter(resultados.values()))["resumo"] if t != "geral"]
    for metrica in ("recall@4", "mrr") if args.detalhe else ("completo",):
        respondiveis = tuple(t for t in tipos if t != "sem_resposta")
        _tabela({n: {t: r["resumo"][t][metrica] for t in respondiveis} for n, r in resultados.items()},
                respondiveis, f"{metrica}/tipo")
    _salvar("busca-informal.json" if informal else "busca.json", resultados)
    return resultados


def cmd_ci(args) -> None:
    from .regressao import BASELINE, ler_baseline, salvar_baseline, verificar_regressao

    resultados = cmd_busca(args)
    geral = {n: r["resumo"]["geral"] for n, r in resultados.items()}
    if args.salvar_baseline:
        salvar_baseline(geral)
        print(f"baseline gravado em {BASELINE.relative_to(DADOS.parent).as_posix()}")
        return
    baseline = ler_baseline()
    if baseline is None:
        sys.exit("Sem baseline. Rode `uv run evals ci --salvar-baseline` e faca commit do arquivo.")
    problemas = verificar_regressao(geral, baseline, args.tolerancia)
    if problemas:
        print("\nREGRESSAO:\n  " + "\n  ".join(problemas))
        sys.exit(1)
    print("\nnenhuma metrica piorou")


def _cliente():
    import anthropic

    from .llm import ClienteMedido

    return ClienteMedido(anthropic.Anthropic())


def cmd_gerar(args) -> None:
    from rag.base import Embedder, Reranker, ler_documentos
    from rag.buscador import Buscador

    from .executar import CONFIGS, gerar_respostas

    casos = amostrar(carregar_golden(), args.por_tipo)
    config = CONFIGS[args.config]
    buscador = Buscador(ler_documentos(), config, Embedder(), Reranker() if config.rerank else None)
    print(f"{len(casos)} perguntas, config {args.config}")
    registros = gerar_respostas(_cliente(), buscador, casos, avancado=args.config == "avancado")
    _salvar(f"respostas-{args.config}.json", registros)


def cmd_julgar(args) -> None:
    from rag.base import Embedder

    from .executar import METRICAS_RESPOSTA, julgar_respostas

    registros = _ler(f"respostas-{args.config}.json")
    juiz = _cliente()
    resultado = julgar_respostas(juiz, Embedder(), carregar_golden(), registros)
    resumo = resultado["resumo"]
    _tabela(resumo, METRICAS_RESPOSTA[:5], args.config)
    _tabela({"media/pergunta": resumo["geral"]}, METRICAS_RESPOSTA[5:], "custo da geracao")
    print(f"\njuiz: {juiz.chamadas} chamadas, {juiz.entrada} tokens de entrada, {juiz.saida} de saida")
    erradas = [c for c in resultado["casos"] if c.get("correta") == 0.0 or c.get("sem_apoio")]
    for c in erradas[: args.mostrar]:
        print(f"\n- {c['id']}: {c.get('motivo', '')}")
        for a in c.get("sem_apoio", []):
            print(f"    sem apoio: {a}")
    _salvar(f"julgamento-{args.config}.json", {**resultado, "juiz": juiz.medida()})


def cmd_pareado(args) -> None:
    from .executar import comparar_respostas

    a, b = _ler(f"respostas-{args.a}.json"), _ler(f"respostas-{args.b}.json")
    contagem = comparar_respostas(_cliente(), carregar_golden(), a, b)
    print(f"\n{args.a} (A) x {args.b} (B): {contagem}")
    if contagem["inconsistente"]:
        print("inconsistente = o juiz mudou de ideia quando a ordem mudou (conta como empate)")


def cmd_calibrar(args) -> None:
    from .juiz import julgar_correcao
    from .metricas import concordancia

    itens = json.loads((DADOS / "calibracao.json").read_text(encoding="utf-8"))
    juiz = _cliente()
    vereditos = []
    for it in itens:
        v = julgar_correcao(juiz, it["pergunta"], it["referencia"], it["resposta"])
        vereditos.append(v.correta)
        marca = "  " if v.correta == it["humano"] else "!!"
        print(f"{marca} humano={it['humano']!s:<5} juiz={v.correta!s:<5} {it['por_que']}: {v.motivo}")
    print(f"\n{concordancia([i['humano'] for i in itens], vereditos)}")


def main() -> None:
    sys.stdout.reconfigure(errors="replace")
    sys.stderr.reconfigure(errors="replace")
    from .executar import CONFIGS

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="comando", required=True)

    for nome in ("busca", "ci"):
        p = sub.add_parser(nome)
        p.add_argument("--configs", nargs="+", choices=list(CONFIGS), default=list(CONFIGS))
        p.add_argument("--detalhe", action="store_true", help="mais metricas por tipo de pergunta")
        if nome == "busca":
            p.add_argument("--informal", action="store_true", help="usa dados/golden-informal.json")
        if nome == "ci":
            p.add_argument("--salvar-baseline", action="store_true")
            p.add_argument("--tolerancia", type=float, default=0.02)

    p = sub.add_parser("gerar")
    p.add_argument("--config", choices=list(CONFIGS), default="modulo5")
    p.add_argument("--por-tipo", type=int, default=2, help="perguntas por tipo (0 = todas as 39)")

    p = sub.add_parser("julgar")
    p.add_argument("--config", choices=list(CONFIGS), default="modulo5")
    p.add_argument("--mostrar", type=int, default=5, help="quantos erros listar")

    p = sub.add_parser("pareado")
    p.add_argument("a", choices=list(CONFIGS))
    p.add_argument("b", choices=list(CONFIGS))

    sub.add_parser("calibrar")

    args = parser.parse_args()
    comandos = {"busca": cmd_busca, "ci": cmd_ci, "gerar": cmd_gerar, "julgar": cmd_julgar,
                "pareado": cmd_pareado, "calibrar": cmd_calibrar}
    try:
        comandos[args.comando](args)
    except TypeError as erro:
        if "authentication" not in str(erro):
            raise
        sys.exit("Sem credencial da Anthropic. Rode `ant auth login` ou defina ANTHROPIC_API_KEY.\n"
                 "Sem credencial, use `evals busca`.")
    except Exception as erro:
        import anthropic

        from .llm import SemVeredito

        if isinstance(erro, (anthropic.APIError, SemVeredito)):
            sys.exit(f"{type(erro).__name__}: {erro}")
        raise


if __name__ == "__main__":
    main()
