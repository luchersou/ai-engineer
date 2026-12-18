"""Etapas 4 e 5, indexacao e retrieval, com pgvector. PRONTO.

Atencao: contem uma solucao do TODO 4 do modulo 3.
"""

import os

import numpy as np
import psycopg
from pgvector.psycopg import register_vector

from .tipos import Trecho

URL = os.getenv("DATABASE_URL", "postgresql://lab:lab@127.0.0.1:5434/lab")


def conectar() -> psycopg.Connection:
    conn = psycopg.connect(URL, autocommit=True, connect_timeout=3)
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    register_vector(conn)
    return conn


def indexar(conn: psycopg.Connection, trechos: list[Trecho], vetores: np.ndarray) -> None:
    """Refaz o indice do zero: simples, e evita misturar chunks de configuracoes diferentes."""
    with conn.transaction():  # se algo falhar no meio, o indice antigo continua valendo
        conn.execute("DROP TABLE IF EXISTS trechos")
        conn.execute(f"""
            CREATE TABLE trechos (
                id bigserial PRIMARY KEY,
                texto text NOT NULL,
                arquivo text NOT NULL,
                pagina int,
                vetor vector({int(vetores.shape[1])}) NOT NULL
            )""")
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO trechos (texto, arquivo, pagina, vetor) VALUES (%s, %s, %s, %s)",
                [(t.texto, t.arquivo, t.pagina, v) for t, v in zip(trechos, vetores, strict=True)],
            )
    # Sem indice HNSW: com dezenas de chunks, a busca exata e instantanea.


def buscar(conn: psycopg.Connection, consulta: np.ndarray, k: int) -> list[Trecho]:
    linhas = conn.execute(
        """SELECT texto, arquivo, pagina, 1 - (vetor <=> %(c)s)
           FROM trechos ORDER BY vetor <=> %(c)s LIMIT %(k)s""",
        {"c": consulta, "k": k},
    ).fetchall()
    return [Trecho(*linha) for linha in linhas]
