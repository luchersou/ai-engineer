"""Ja passa: leitores e armazem. O ultimo teste precisa do Docker."""

from pathlib import Path

import numpy as np
import psycopg
import pytest

from rag import armazem
from rag.chunking import chunk_pagina, criar_trechos
from rag.leitores import ler_pasta
from rag.tipos import Pagina, Trecho

DOCUMENTOS = Path(__file__).parents[1] / "documentos"


def test_le_os_tres_formatos_e_guarda_a_pagina_do_pdf():
    paginas = ler_pasta(DOCUMENTOS)
    assert {p.arquivo for p in paginas} == {"beneficios.html", "manual-viagens.pdf", "seguranca.md"}
    assert [p.numero for p in paginas if p.arquivo.endswith(".pdf")] == [1, 2, 3]
    assert "alimentação" in " ".join(p.texto for p in paginas).lower()  # acentos intactos


def test_html_sem_menu_script_e_rodape():
    html = next(p.texto for p in ler_pasta(DOCUMENTOS) if p.arquivo.endswith(".html"))
    assert "auxílio-creche" in html
    for lixo in ("console.log", "Contato", "direitos reservados"):
        assert lixo not in html


def test_trecho_lembra_de_onde_veio():
    trechos = criar_trechos([Pagina(" a ", "x.pdf", 3), Pagina("  \n ", "y.md")], chunk_pagina)
    assert trechos == [Trecho("a", "x.pdf", 3)]  # so espaco em branco nao vira chunk
    assert trechos[0].referencia == "x.pdf, p. 3"
    assert Trecho("b", "y.md").referencia == "y.md"


def test_indexar_e_buscar():
    try:
        conn = armazem.conectar()
    except psycopg.OperationalError:
        pytest.skip("Postgres fora do ar: rode `docker compose up -d --wait`")
    with conn, conn.transaction(force_rollback=True):  # nao mexe no seu indice
        armazem.indexar(conn, [Trecho("a", "x.pdf", 1), Trecho("b", "y.md")], np.eye(2, dtype=np.float32))
        achados = armazem.buscar(conn, np.array([0.0, 1.0], dtype=np.float32), k=1)
        assert achados == [Trecho("b", "y.md", None, 1.0)]
