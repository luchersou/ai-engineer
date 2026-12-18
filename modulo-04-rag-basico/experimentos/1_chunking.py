"""Qual chunking acha mais respostas? Sem chave e sem Docker. Precisa dos TODOs 1 e 2.

Para cada pergunta de dados/perguntas.json sabemos um trecho que tem a resposta.
Acerto@k = fracao das perguntas em que esse trecho esta em algum dos k primeiros chunks.
E o numero que o modulo 5 vai tentar bater.

Uso: uv run python experimentos/1_chunking.py [--erros]
"""

import json
import sys
from functools import partial
from pathlib import Path

import numpy as np

from rag.chunking import chunk_fixo, chunk_pagina, chunk_recursivo, criar_trechos
from rag.embedder import Embedder
from rag.leitores import ler_pasta

RAIZ = Path(__file__).parents[1]
sys.stdout.reconfigure(errors="replace")


def limpar(texto: str) -> str:
    return " ".join(texto.split())  # o PDF quebra linha no meio das frases


paginas = ler_pasta(RAIZ / "documentos")
casos = json.loads((RAIZ / "dados" / "perguntas.json").read_text(encoding="utf-8"))
texto_total = limpar(" ".join(p.texto for p in paginas))
for c in casos:
    assert c["trecho"] in texto_total, f"gabarito errado: {c}"

embedder = Embedder()
consultas = np.array([embedder.consulta(c["pergunta"]) for c in casos])

configuracoes = {
    "pagina inteira": chunk_pagina,
    "fixo 400, sem overlap": partial(chunk_fixo, tamanho=400, sobreposicao=0),
    "fixo 400, overlap 80": partial(chunk_fixo, tamanho=400, sobreposicao=80),
    "recursivo 200": partial(chunk_recursivo, tamanho=200),
    "recursivo 400": partial(chunk_recursivo, tamanho=400),
    "recursivo 1500": partial(chunk_recursivo, tamanho=1500),
}

print(f"{len(casos)} perguntas\n")
print(f"{'chunking':<24} {'chunks':>6} {'acerto@1':>9} {'acerto@4':>9} {'contexto':>10}")
for nome, chunker in configuracoes.items():
    try:
        trechos = criar_trechos(paginas, chunker)
    except NotImplementedError as erro:
        print(f"{nome:<24} {erro}")
        continue
    similaridades = consultas @ embedder.documentos([t.texto for t in trechos]).T
    ordem = np.argsort(-similaridades, axis=1)
    # Posicao do primeiro chunk que contem a resposta (0 = primeiro lugar).
    posicoes = [
        next((i for i, j in enumerate(linha) if c["trecho"] in limpar(trechos[j].texto)), None)
        for c, linha in zip(casos, ordem)
    ]
    acerto = {k: np.mean([p is not None and p < k for p in posicoes]) for k in (1, 4)}
    # Quanto texto vai para o modelo com k=4: acerto alto com contexto enorme custa caro.
    contexto = np.mean([sum(len(trechos[j].texto) for j in linha[:4]) for linha in ordem])
    print(f"{nome:<24} {len(trechos):>6} {acerto[1]:>9.0%} {acerto[4]:>9.0%} {contexto:>7.0f} car")
    if "--erros" in sys.argv:
        for c, p in zip(casos, posicoes):
            if p is None or p >= 4:
                lugar = "cortada ao meio" if p is None else f"posicao {p + 1}"
                print(f"    perdeu ({lugar}): {c['pergunta']}")
