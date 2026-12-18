"""Compara modulo 4, modulo 5 e cada tecnica avancada, somando uma por vez. Sem chave.

Um caso conta como certo quando o contexto entregue ao modelo tem TUDO o que a resposta
precisa. Em "sem_resposta", o certo e nao entregar nada.

Uso: uv run python experimentos/comparar.py [--erros]     (leva alguns minutos em CPU)
"""

import json
import sys
import time
from dataclasses import replace

from rag.base import RAIZ, Embedder, Reranker, ler_documentos
from rag.buscador import MODULO_4, MODULO_5, Buscador, Config

sys.stdout.reconfigure(errors="replace")


def limpar(texto: str) -> str:
    return " ".join(texto.split())


def acertou(caso: dict, trechos: list) -> bool:
    if caso["tipo"] == "sem_resposta":
        return not trechos
    textos = [limpar(t.texto) for t in trechos if caso.get("arquivo") in (None, t.arquivo)]
    if caso.get("juntos"):  # em tabela, o numero so faz sentido junto do cabecalho
        return any(all(p in t for p in caso["trechos"]) for t in textos)
    return all(any(p in t for t in textos) for p in caso["trechos"])


casos = json.loads((RAIZ / "dados" / "perguntas.json").read_text(encoding="utf-8"))
tipos = list(dict.fromkeys(c["tipo"] for c in casos))

pais = replace(MODULO_5, pais=True)
contexto = replace(pais, contexto=True)
imagens = replace(contexto, imagens=True)
grafo = replace(imagens, grafo=True)
configuracoes = {
    "modulo 4": MODULO_4,
    "modulo 5": MODULO_5,
    "+ parent-document": pais,
    "+ contextual retrieval": contexto,
    "+ imagens": imagens,
    "+ grafo": grafo,
    "+ corretivo": Config(),
}

documentos, embedder, reranker = ler_documentos(), Embedder(), Reranker()
print(f"{len(casos)} perguntas: " + ", ".join(f"{t} {sum(c['tipo'] == t for c in casos)}" for t in tipos) + "\n")
print(f"{'configuracao':<24} {'total':>6} " + " ".join(f"{t:>12}" for t in tipos) + f" {'contexto':>11}")
inicio = time.perf_counter()
for nome, config in configuracoes.items():
    try:
        buscador = Buscador(documentos, config, embedder, reranker)
        resultados = [buscador.buscar(c["pergunta"]) for c in casos]
    except NotImplementedError as erro:
        print(f"{nome:<24} {erro}")
        continue
    certos = [acertou(c, r.trechos) for c, r in zip(casos, resultados)]
    colunas = []
    for tipo in tipos:
        grupo = [ok for ok, c in zip(certos, casos) if c["tipo"] == tipo]
        colunas.append(f"{f'{sum(grupo)}/{len(grupo)}':>12}")
    caracteres = sum(len(t.texto) for r in resultados for t in r.trechos) / len(casos)
    print(f"{nome:<24} {sum(certos) / len(casos):>6.0%} {' '.join(colunas)} {caracteres:>7.0f} car", flush=True)
    if "--erros" in sys.argv:
        for c, ok in zip(casos, certos):
            if not ok:
                print(f"      {c['tipo']}: {c['pergunta']}")
print(f"\n{time.perf_counter() - inicio:.0f}s no total")
