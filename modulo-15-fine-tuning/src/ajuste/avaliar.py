"""Recall@k e MRR, so com o embedder (sem BM25, sem reranker). PRONTO.

Atencao: contem a solucao do TODO 1 do modulo 7 (recall e rank reciproco), escrita de outro jeito.
"""

import numpy as np
from rag.tipos import Trecho

from .corpus import Pergunta
from .dados import limpar

K = 4


def relevantes(pergunta: Pergunta, ordem: list[Trecho]) -> list[set[str]]:
    """Para cada trecho, na ordem da busca, quais evidencias ele tem."""
    saida = []
    for t in ordem:
        texto = limpar(t.texto)
        ok = pergunta.arquivo in (None, t.arquivo)
        saida.append({e for e in pergunta.evidencias if ok and e in texto})
    return saida


def avaliar(modelo, perguntas: list[Pergunta], trechos: list[Trecho], k: int = K) -> dict:
    """`modelo` precisa de `.encode(textos, normalize_embeddings=True)` (SentenceTransformer)."""
    vetores = modelo.encode([t.texto_busca for t in trechos], normalize_embeddings=True)
    consultas = modelo.encode([p.pergunta for p in perguntas], normalize_embeddings=True)
    casos = []
    for p, q in zip(perguntas, consultas):
        ordem = [trechos[i] for i in np.argsort(-(vetores @ q), kind="stable")[:10]]
        achadas = relevantes(p, ordem)
        primeiro = next((i for i, a in enumerate(achadas, start=1) if a), None)
        casos.append(
            {
                "id": p.id,
                "tipo": p.tipo,
                f"recall@{k}": len(set().union(*achadas[:k])) / len(p.evidencias),
                "mrr": 1 / primeiro if primeiro else 0.0,  # ate o 10o
                "primeiro": ordem[0].referencia,
            }
        )
    metricas = (f"recall@{k}", "mrr")
    tipos = dict.fromkeys(c["tipo"] for c in casos)
    grupos = {"geral": casos, **{t: [c for c in casos if c["tipo"] == t] for t in tipos}}
    return {
        "resumo": {g: {m: float(np.mean([c[m] for c in cs])) for m in metricas} for g, cs in grupos.items()},
        "casos": casos,
    }
