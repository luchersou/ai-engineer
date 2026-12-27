"""Pesquisa em paralelo (Send) com a busca de verdade. Roda SEM chave.

O plano e a juncao, que num produto seriam o modelo, aqui sao funcoes fixas: o que interessa
e ver os ramos rodando ao mesmo tempo e quanto isso economiza.

Uso: uv run python experimentos/paralelo.py
"""

import itertools
import sys
import time

from agente_pesquisa.montagem import criar_busca_real
from agente_pesquisa.paralelo import montar_pesquisa_paralela

sys.stdout.reconfigure(errors="replace")

PARTES = [
    "em quantos dias a Autopecas Sul paga?",
    "quem lidera a equipe Prisma?",
    "o que significa o erro RN-6305?",
]
LATENCIA = 1.0  # segundos: imita uma busca remota, que passa o tempo esperando a rede

busca = criar_busca_real()
for p in PARTES:
    busca.invoke(p)  # carrega os modelos e as notas: a busca "remota" abaixo so mede a espera


rodada = itertools.count()


def local(parte: str) -> str:
    # O reranker guarda as notas de cada pergunta. Sem o sufixo, a 2a medicao leria tudo da memoria.
    return busca.invoke(f"{parte} ({next(rodada)})")


def remota(parte: str) -> str:
    time.sleep(LATENCIA)
    return busca.invoke(parte)


def juntar(_, achados) -> str:
    return "\n".join(f"- {a['pergunta']}\n    {a['texto'].splitlines()[0]}" for a in achados)


for nome, buscar in (("busca local (gasta CPU)", local), (f"busca com {LATENCIA:.0f}s de rede", remota)):
    grafo = montar_pesquisa_paralela(lambda _: PARTES, buscar, juntar)
    inicio = time.perf_counter()
    for parte in PARTES:
        buscar(parte)
    sequencia = time.perf_counter() - inicio
    inicio = time.perf_counter()
    saida = grafo.invoke({"pergunta": "resumo do dia"})
    paralelo = time.perf_counter() - inicio
    print(f"{nome:<26} em sequencia {sequencia:.2f}s   em paralelo {paralelo:.2f}s")

print(f"\n{saida['resposta']}")
