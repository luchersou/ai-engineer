"""Busca no Postgres com pgvector.

Operadores de distancia (todos: menor = mais parecido):
    <=>  cosseno      <->  euclidiana      <#>  produto escalar, com sinal trocado
"""

import os

import numpy as np
import psycopg
from pgvector.psycopg import register_vector
from psycopg.sql import SQL, Identifier, Literal

from .memoria import Achado

URL = os.getenv("DATABASE_URL", "postgresql://lab:lab@127.0.0.1:5433/lab")


def conectar() -> psycopg.Connection:
    conn = psycopg.connect(URL, autocommit=True, connect_timeout=3)
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    register_vector(conn)  # ensina o psycopg a converter numpy <-> vector
    return conn


def recriar_tabela(conn: psycopg.Connection, tabela: str, dimensoes: int) -> None:
    """Uma tabela por modelo: vetores de modelos diferentes nao sao comparaveis."""
    # Identifier e Literal montam SQL com seguranca; nunca use f-string para isso.
    conn.execute(SQL("DROP TABLE IF EXISTS {}").format(Identifier(tabela)))
    conn.execute(
        SQL("CREATE TABLE {} (id bigserial PRIMARY KEY, texto text NOT NULL, vetor vector({}) NOT NULL)")
        .format(Identifier(tabela), Literal(dimensoes))
    )


def inserir(conn: psycopg.Connection, tabela: str, textos: list[str], vetores: np.ndarray) -> None:
    """COPY e o jeito rapido de inserir em lote no Postgres."""
    comando = SQL("COPY {} (texto, vetor) FROM STDIN WITH (FORMAT BINARY)").format(Identifier(tabela))
    with conn.cursor().copy(comando) as copy:
        copy.set_types(["text", "vector"])
        for texto, vetor in zip(textos, vetores, strict=True):
            copy.write_row((texto, vetor))
    conn.execute(SQL("ANALYZE {}").format(Identifier(tabela)))  # estatisticas para o planejador


def buscar(conn: psycopg.Connection, tabela: str, consulta: np.ndarray, k: int = 3) -> list[Achado]:
    """Os k textos mais parecidos por cosseno.

    O `<=>` da a DISTANCIA de cosseno, entao similaridade = 1 - distancia. O ORDER BY usa a
    distancia pura: com `1 - (...)` o resultado seria igual, mas o Postgres ignoraria o indice.
    """
    linhas = conn.execute(
        SQL(
            "SELECT texto, 1 - (vetor <=> %(consulta)s) FROM {} "
            "ORDER BY vetor <=> %(consulta)s LIMIT %(k)s"
        ).format(Identifier(tabela)),
        {"consulta": consulta, "k": k},
    ).fetchall()
    return [Achado(texto, similaridade) for texto, similaridade in linhas]


def criar_indice(conn: psycopg.Connection, tabela: str, tipo: str) -> None:
    """Cria um indice aproximado na coluna vetor. `tipo` e "hnsw" ou "ivfflat".

    `vector_cosine_ops` precisa combinar com o `<=>` da busca. Se nao combinar, nao ha
    erro: o indice so nunca e usado.
    """
    nome = Identifier(tabela)
    if tipo == "hnsw":
        conn.execute(SQL("CREATE INDEX ON {} USING hnsw (vetor vector_cosine_ops)").format(nome))
    elif tipo == "ivfflat":
        # Os grupos saem dos dados que ja estao na tabela: crie este indice DEPOIS de inserir.
        # lists = linhas / 1000 e a sugestao do pgvector para ate 1 milhao de linhas.
        (linhas,) = conn.execute(SQL("SELECT count(*) FROM {}").format(nome)).fetchone()
        conn.execute(
            SQL("CREATE INDEX ON {} USING ivfflat (vetor vector_cosine_ops) WITH (lists = {})")
            .format(nome, Literal(max(1, linhas // 1000)))
        )
    else:
        raise ValueError(f"tipo de indice desconhecido: {tipo}. Use hnsw ou ivfflat")


def plano(conn: psycopg.Connection, tabela: str, consulta: np.ndarray, k: int = 3) -> str:
    """Mostra como o Postgres executaria a busca. Procure "Index Scan" ou "Seq Scan"."""
    linhas = conn.execute(
        SQL("EXPLAIN SELECT texto FROM {} ORDER BY vetor <=> %s LIMIT %s").format(Identifier(tabela)),
        (consulta, k),
    ).fetchall()
    return "\n".join(linha[0] for linha in linhas)
