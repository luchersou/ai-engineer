import uuid

import psycopg
import pytest

from busca import banco


@pytest.fixture(scope="session")
def conexao():
    try:
        conn = banco.conectar()
    except psycopg.OperationalError:
        pytest.skip("Postgres fora do ar: rode `docker compose up -d --wait`")
    with conn:
        yield conn


@pytest.fixture
def tabela(conexao):
    """Nome unico por teste, apagada no fim: nao toca nas tabelas da CLI."""
    nome = f"teste_{uuid.uuid4().hex}"
    yield nome
    conexao.execute(banco.SQL("DROP TABLE IF EXISTS {}").format(banco.Identifier(nome)))
