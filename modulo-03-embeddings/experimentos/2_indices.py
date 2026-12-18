"""Busca exata x IVFFlat x HNSW: tempo e recall. Precisa dos TODOs 4 e 5 e do Postgres.

Recall@10 = dos 10 vizinhos verdadeiros, quantos o indice achou. A busca exata e o gabarito.
Os vetores sao sinteticos, agrupados em temas, para ter volume sem baixar uma base.

Uso: uv run python experimentos/2_indices.py [quantidade de vetores]
"""

import sys
import time

import numpy as np

from busca import banco
from busca.similaridade import normalizar

N = int(sys.argv[1]) if len(sys.argv) > 1 else 30_000
DIM, TEMAS, CONSULTAS, K = 128, 200, 50, 10
TABELA = "experimento_indices"

rng = np.random.default_rng(42)
centros = rng.normal(size=(TEMAS, DIM))


def amostrar(n: int) -> np.ndarray:
    ruido = rng.normal(scale=1.0, size=(n, DIM))
    return normalizar(centros[rng.integers(TEMAS, size=n)] + ruido).astype(np.float32)


def medir(conn, consultas) -> tuple[list[set[str]], float]:
    """Devolve os textos achados em cada consulta e a mediana do tempo, em ms."""
    achados, tempos = [], []
    for c in consultas:
        inicio = time.perf_counter()
        resultado = banco.buscar(conn, TABELA, c, K)
        tempos.append((time.perf_counter() - inicio) * 1000)
        achados.append({a.texto for a in resultado})
    return achados, float(np.median(tempos))


with banco.conectar() as conn:
    print(f"Inserindo {N} vetores de {DIM} dimensoes...")
    banco.recriar_tabela(conn, TABELA, DIM)
    banco.inserir(conn, TABELA, [str(i) for i in range(N)], amostrar(N))
    consultas = amostrar(CONSULTAS)

    try:
        medir(conn, consultas[:5])  # aquece o cache, para nao prejudicar quem roda primeiro
        gabarito, ms = medir(conn, consultas)
        print(f"\n{'busca':<26} {'criar':>8} {'consulta':>10} {'recall@10':>10}")
        print(f"{'exata (sem indice)':<26} {'-':>8} {ms:>8.1f}ms {1:>10.0%}")

        for tipo, parametro, valores in [
            ("ivfflat", "ivfflat.probes", (1, 3, 10)),
            ("hnsw", "hnsw.ef_search", (10, 40, 200)),
        ]:
            inicio = time.perf_counter()
            banco.criar_indice(conn, TABELA, tipo)
            criar = f"{time.perf_counter() - inicio:.1f}s"
            for valor in valores:
                conn.execute("SELECT set_config(%s, %s, false)", (parametro, str(valor)))
                achados, ms = medir(conn, consultas)
                recall = np.mean([len(a & g) / K for a, g in zip(achados, gabarito)])
                print(f"{f'{parametro}={valor}':<26} {criar:>8} {ms:>8.1f}ms {recall:>10.0%}")
            if "Index Scan" not in banco.plano(conn, TABELA, consultas[0], K):
                print("  ATENCAO: o indice nao foi usado; este numero e de busca exata.")
            # Remove o indice para o proximo teste comecar do zero.
            for (nome,) in conn.execute(
                "SELECT indexname FROM pg_indexes WHERE tablename = %s AND indexname NOT LIKE '%%_pkey'",
                (TABELA,),
            ).fetchall():
                conn.execute(banco.SQL("DROP INDEX {}").format(banco.Identifier(nome)))
    finally:
        conn.execute(banco.SQL("DROP TABLE IF EXISTS {}").format(banco.Identifier(TABELA)))
