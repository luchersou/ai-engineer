"""Mede o baseline e cada melhoria, somando uma por vez. Sem chave e sem Docker.

Acerto@k = fracao das perguntas em que o trecho com a resposta, do documento CERTO, esta
entre os k primeiros. Um valor da versao revogada conta como erro.

Uso:
    uv run python experimentos/comparar.py
    uv run python experimentos/comparar.py --erros   # mostra o que cada configuracao perdeu
    uv run python experimentos/comparar.py --llm     # inclui multi-query e HyDE (usa a API)
"""

import json
import sys
import time
from dataclasses import replace

from rag.buscador import BASELINE, Buscador, Config
from rag.consulta import buscar_com_variacoes, gerar_variacoes, hyde
from rag.leitores import RAIZ, ler_documentos
from rag.modelos import RERANKER, RERANKER_INGLES, Embedder, Reranker

sys.stdout.reconfigure(errors="replace")
K = 4
TIPOS = ("versao", "literal", "parafrase")


def limpar(texto: str) -> str:
    return " ".join(texto.split())


documentos = ler_documentos()
casos = json.loads((RAIZ / "dados" / "perguntas.json").read_text(encoding="utf-8"))
por_arquivo = {d.arquivo: limpar(d.markdown) for d in documentos}
for c in casos:
    assert c["trecho"] in por_arquivo[c["arquivo"]], f"gabarito errado: {c}"

estrutura = replace(BASELINE, chunking="estrutura")
filtro = replace(estrutura, so_vigentes=True)
hibrida = replace(filtro, hibrida=True)
configuracoes: list[tuple[str, Config, str | None]] = [
    ("baseline (modulo 4)", BASELINE, None),
    ("  chunking semantico", replace(BASELINE, chunking="semantico"), None),
    ("+ estrutura", estrutura, None),
    ("+ filtro de vigencia", filtro, None),
    ("+ hibrida (BM25 + RRF)", hibrida, None),
    ("+ rerank so ingles", replace(hibrida, rerank=True), RERANKER_INGLES),
    ("+ rerank multilingue", replace(hibrida, rerank=True), RERANKER),
    # Ablacao: tira uma peca do conjunto completo, para ver se ela faz falta.
    ("  o mesmo, sem hibrida", replace(filtro, rerank=True), RERANKER),
]


def avaliar(nome: str, buscar) -> None:
    posicoes, inicio = [], time.perf_counter()
    for c in casos:
        achados = buscar(c["pergunta"])
        posicoes.append(next(
            (i for i, t in enumerate(achados) if t.arquivo == c["arquivo"] and c["trecho"] in limpar(t.texto)),
            None,
        ))
    ms = (time.perf_counter() - inicio) / len(casos) * 1000

    def acerto(k: int, tipo: str | None = None) -> str:
        grupo = [p for p, c in zip(posicoes, casos) if tipo in (None, c["tipo"])]
        return f"{sum(p is not None and p < k for p in grupo) / len(grupo):.0%}"

    print(f"{nome:<24} {acerto(1):>9} {acerto(K):>9}   "
          + " ".join(f"{acerto(1, t):>10}" for t in TIPOS) + f" {ms:>8.0f}ms")
    if "--erros" in sys.argv:
        for c, p in zip(casos, posicoes):
            if p != 0:
                print(f"      {'fora' if p is None else f'{p + 1}o'}: {c['pergunta']}")


embedder = Embedder()
print(f"{len(casos)} perguntas\n")
print(f"{'':<24} {'':>9} {'':>9}   {'acerto@1 por tipo de pergunta':^32}")
print(f"{'configuracao':<24} {'acerto@1':>9} {f'acerto@{K}':>9}   "
      + " ".join(f"{t:>10}" for t in TIPOS) + f" {'tempo':>10}")
for nome, config, modelo in configuracoes:
    try:
        buscador = Buscador(documentos, config, embedder, Reranker(modelo) if modelo else None)
        avaliar(nome, lambda p: buscador.buscar(p, K))
    except NotImplementedError as erro:
        print(f"{nome:<24} {erro}")

if "--llm" in sys.argv:
    import anthropic

    cliente = anthropic.Anthropic()
    buscador = Buscador(documentos, hibrida, embedder)
    for nome, expandir in [
        ("hibrida + multi-query", lambda p: gerar_variacoes(cliente, p)),
        ("hibrida + HyDE", lambda p: [hyde(cliente, p)]),
    ]:
        avaliar(nome, lambda p: buscar_com_variacoes(buscador.candidatos, p, expandir(p), 10)[:K])
