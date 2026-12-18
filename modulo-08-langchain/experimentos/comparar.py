"""A tabela do modulo 5, refeita com a versao LangChain. Sem chave.

Mesmas perguntas, mesma regua: acerto@k = o trecho com a resposta, do documento CERTO,
esta entre os k primeiros. Se a refatoracao nao piorou nada, os numeros batem com o
README do modulo 5.

Uso: uv run python experimentos/comparar.py [--erros]
"""

import json
import sys
import time
from dataclasses import replace

from rag_lc.busca import BASELINE, cortar, indexar, montar_buscador
from rag_lc.leitores import MODULO_5, LeitorDocumentos
from rag_lc.modelos import CrossEncoder, EmbeddingsLocais, Reordenador

sys.stdout.reconfigure(errors="replace")
K = 4
TIPOS = ("versao", "literal", "parafrase")


def limpar(texto: str) -> str:
    return " ".join(texto.split())


casos = json.loads((MODULO_5 / "dados" / "perguntas.json").read_text(encoding="utf-8"))

estrutura = replace(BASELINE, chunking="estrutura")
filtro = replace(estrutura, so_vigentes=True)
hibrida = replace(filtro, hibrida=True)
configuracoes = [
    ("baseline (modulo 4)", BASELINE),
    ("+ estrutura", estrutura),
    ("+ filtro de vigencia", filtro),
    ("+ hibrida (BM25 + RRF)", hibrida),
    ("+ rerank multilingue", replace(hibrida, rerank=True)),
]


def avaliar(nome: str, buscador) -> None:
    posicoes, inicio = [], time.perf_counter()
    for c in casos:
        achados = buscador.invoke(c["pergunta"])
        posicoes.append(next(
            (i for i, d in enumerate(achados)
             if d.metadata["arquivo"] == c["arquivo"] and c["trecho"] in limpar(d.page_content)),
            None,
        ))
    ms = (time.perf_counter() - inicio) / len(casos) * 1000

    def acerto(k: int, tipo: str | None = None) -> str:
        grupo = [p for p, c in zip(posicoes, casos) if tipo in (None, c["tipo"])]
        return f"{sum(p is not None and p < k for p in grupo) / len(grupo):.0%}"

    print(f"{nome:<24} {acerto(1):>9} {acerto(K):>9}   "
          + " ".join(f"{acerto(1, t):>10}" for t in TIPOS) + f" {ms:>8.0f}ms", flush=True)
    if "--erros" in sys.argv:
        for c, p in zip(casos, posicoes):
            if p != 0:
                print(f"      {'fora' if p is None else f'{p + 1}o'}: {c['pergunta']}")


documentos = LeitorDocumentos().load()
embeddings = EmbeddingsLocais()
reranker = Reordenador(pontuar=CrossEncoder().pontuar)
indices = {}  # um indice por tipo de chunking: o embedding e a parte cara

print(f"{len(casos)} perguntas\n")
print(f"{'configuracao':<24} {'acerto@1':>9} {f'acerto@{K}':>9}   "
      + " ".join(f"{t:>10}" for t in TIPOS) + f" {'tempo':>10}")
for nome, config in configuracoes:
    try:
        if config.chunking not in indices:
            trechos = cortar(documentos, config)
            indices[config.chunking] = (trechos, indexar(trechos, embeddings))
        trechos, loja = indices[config.chunking]
        avaliar(nome, montar_buscador(trechos, loja, config, reranker, K))
    except NotImplementedError as erro:
        print(f"{nome:<24} {erro}")
