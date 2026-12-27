"""Linha de comando.

    uv run ajuste vazamento            treino x teste
    uv run ajuste base                 mede o embedder original
    uv run ajuste treinar              fine-tune completo
    uv run ajuste treinar --lora       so os adaptadores LoRA
    uv run ajuste comparar             lado a lado
    uv run ajuste instrucoes           dataset de SFT em JSONL
"""

import argparse
import json
import sys
import time
from pathlib import Path

from .avaliar import avaliar
from .corpus import ESTADO, MODELO_BASE, carregar_teste, carregar_treino, trechos


def carregar_base():
    from rag.base import CACHE
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(MODELO_BASE, cache_folder=CACHE, device="cpu")


def _tamanho(caminho: Path) -> int:
    if caminho.is_file():
        return caminho.stat().st_size
    return sum(p.stat().st_size for p in caminho.rglob("*") if p.is_file())


def _medir(modelo, nome: str, extra: dict) -> dict:
    lista = trechos()
    resultado = {
        "nome": nome,
        "teste": avaliar(modelo, carregar_teste(), lista),
        "treino": avaliar(modelo, carregar_treino(), lista),
        **extra,
    }
    ESTADO.mkdir(exist_ok=True)
    (ESTADO / f"resultado-{nome}.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=1), encoding="utf-8")
    geral, treino = resultado["teste"]["resumo"]["geral"], resultado["treino"]["resumo"]["geral"]
    print(f"{nome}: teste recall@4 {geral['recall@4']:.3f}, mrr {geral['mrr']:.3f} | "
          f"treino recall@4 {treino['recall@4']:.3f}, mrr {treino['mrr']:.3f}")
    return resultado


def vazamento() -> bool:
    from .dados import checar_vazamento

    achados = checar_vazamento(carregar_treino(), carregar_teste())
    for treino, teste, nota in achados:
        print(f"  {nota:.2f}  {treino} ~ {teste}")
    print("sem vazamento" if not achados else f"{len(achados)} par(es) parecido(s) demais: tire do treino")
    return not achados


def treinar(a) -> None:
    from .dados import montar_pares
    from .treino import treinar as laco

    if not vazamento():
        sys.exit(1)
    pares = montar_pares(carregar_treino(), trechos())
    modelo = carregar_base()
    nome = "lora" if a.lora else "completo"
    taxa = a.taxa or (1e-3 if a.lora else 2e-5)  # LoRA parte de zero (B = 0): precisa de passo maior
    if a.lora:
        from .lora import aplicar_lora

        aplicar_lora(modelo, r=a.r, alpha=2 * a.r, semente=a.semente)
    print(f"{len(pares)} pares, {nome}, {a.epocas} epocas, lote {a.lote}, taxa {taxa:g}")
    rel = laco(modelo, pares, epocas=a.epocas, lote=a.lote, taxa=taxa, semente=a.semente,
               com_negativos=not a.sem_negativos)
    print(f"  {rel.treinaveis:,} de {rel.total:,} parametros treinados ({rel.treinaveis / rel.total:.2%}), "
          f"{rel.segundos:.0f}s")

    if a.lora:
        import torch

        from .lora import pesos_do_adaptador

        destino = ESTADO / "adaptador-lora.pt"
        ESTADO.mkdir(exist_ok=True)
        torch.save({"r": a.r, "pesos": pesos_do_adaptador(modelo)}, destino)
    else:
        destino = ESTADO / "modelo-completo"
        modelo.save(str(destino))
    extra = {"perdas": rel.perdas, "segundos": rel.segundos, "treinaveis": rel.treinaveis,
             "total": rel.total, "salvo": str(destino.relative_to(ESTADO.parent)), "bytes": _tamanho(destino)}
    _medir(modelo, nome, extra)


def comparar() -> None:
    nomes = [n for n in ("base", "completo", "lora") if (ESTADO / f"resultado-{n}.json").exists()]
    if not nomes:
        print("nada medido ainda: rode `uv run ajuste base` e `uv run ajuste treinar`")
        return
    r = {n: json.loads((ESTADO / f"resultado-{n}.json").read_text(encoding="utf-8")) for n in nomes}
    print(f"{'':22}" + "".join(f"{n:>18}" for n in nomes))
    for conjunto in ("teste", "treino"):
        for grupo in r[nomes[0]][conjunto]["resumo"]:
            for m in ("recall@4", "mrr"):
                valores = "".join(f"{r[n][conjunto]['resumo'][grupo][m]:>18.3f}" for n in nomes)
                print(f"{conjunto + ' ' + grupo + ' ' + m:22}{valores}")
        print()
    for chave, formato in (("treinaveis", "{:,}"), ("segundos", "{:.0f} s"), ("bytes", "{:.1f} MB")):
        valores = []
        for n in nomes:
            v = r[n].get(chave)
            valores.append("-" if v is None else formato.format(v / 1e6 if chave == "bytes" else v))
        print(f"{chave:22}" + "".join(f"{v:>18}" for v in valores))

    # O que mudou, pergunta a pergunta, no teste
    if len(nomes) > 1:
        print("\nprimeiro trecho achado no teste, quando mudou:")
        casos = {n: {c["id"]: c for c in r[n]["teste"]["casos"]} for n in nomes}
        for id_ in casos[nomes[0]]:
            primeiros = [casos[n][id_]["primeiro"] for n in nomes]
            if len(set(primeiros)) > 1:
                print(f"  {id_}: " + " | ".join(f"{n}: {p}" for n, p in zip(nomes, primeiros)))


def instrucoes() -> None:
    from transformers import AutoTokenizer
    from rag.base import CACHE

    from .instrucoes import IGNORAR, gravar_jsonl, mascara_de_perda, montar_dataset

    exemplos = montar_dataset(carregar_treino(), trechos())
    destino = ESTADO / "instrucoes.jsonl"
    gravar_jsonl(exemplos, destino)

    # Tokenizador de verdade so para contar: o de um LLM daria numeros parecidos
    tok = AutoTokenizer.from_pretrained(MODELO_BASE, cache_dir=CACHE)
    tokenizar = lambda t: tok.encode(t, add_special_tokens=False)  # noqa: E731
    total = com_perda = 0
    for e in exemplos:
        ids, rotulos = mascara_de_perda(e["messages"], tokenizar)
        total += len(ids)
        com_perda += sum(r != IGNORAR for r in rotulos)
    print(f"{len(exemplos)} exemplos -> {destino}")
    print(f"{total:,} tokens, {com_perda:,} com perda ({com_perda / total:.0%}); o resto e prompt")
    print(json.dumps(exemplos[1], ensure_ascii=False, indent=1))


def main() -> None:
    p = argparse.ArgumentParser(prog="ajuste")
    sub = p.add_subparsers(dest="comando", required=True)
    sub.add_parser("vazamento")
    sub.add_parser("base")
    t = sub.add_parser("treinar")
    t.add_argument("--lora", action="store_true")
    t.add_argument("--epocas", type=int, default=2)
    t.add_argument("--lote", type=int, default=16)
    t.add_argument("--taxa", type=float)
    t.add_argument("--r", type=int, default=8)
    t.add_argument("--semente", type=int, default=0, help="mude para ver quanto do resultado e sorte")
    t.add_argument("--sem-negativos", action="store_true", help="so os negativos do proprio lote")
    sub.add_parser("comparar")
    sub.add_parser("instrucoes")
    a = p.parse_args()

    inicio = time.perf_counter()
    if a.comando == "vazamento":
        vazamento()
    elif a.comando == "base":
        _medir(carregar_base(), "base", {})
    elif a.comando == "treinar":
        treinar(a)
    elif a.comando == "comparar":
        comparar()
    elif a.comando == "instrucoes":
        instrucoes()
    print(f"({time.perf_counter() - inicio:.0f}s)", file=sys.stderr)
