"""TODO 6: o streaming em SSE."""

import json

import pytest
from falsos import limitador_folgado, provedor, servico
from fastapi.testclient import TestClient

from producao.api import criar_app
from producao.provedores import ErroProvedor, SemProvedor, Texto
from producao.servico import Fim, Fontes
from producao.sse import evento, transmitir


def ler(texto: str) -> list[tuple[str, dict]]:
    """Parser de SSE minimo: blocos separados por linha em branco."""
    saida = []
    for bloco in texto.strip().split("\n\n"):
        linhas = dict(l.split(": ", 1) for l in bloco.split("\n"))
        saida.append((linhas["event"], json.loads(linhas["data"])))
    return saida


def test_formato_de_um_evento():
    assert evento("texto", {"texto": "Olá\nmundo"}) == 'event: texto\ndata: {"texto": "Olá\\nmundo"}\n\n'


def test_converte_os_eventos_do_servico():
    eventos = [Fontes(["a.md"]), Texto("Oi"), Fim("eco", "eco", 1, 2, False)]
    assert ler("".join(transmitir(iter(eventos)))) == [
        ("fontes", {"fontes": ["a.md"]}),
        ("texto", {"texto": "Oi"}),
        ("fim", {"provedor": "eco", "modelo": "eco", "entrada": 1, "saida": 2, "cache": False}),
    ]


def falhando(erro):
    yield Fontes([])
    yield Texto("Meia")
    raise erro


@pytest.mark.parametrize("erro", [SemProvedor("todos"), ErroProvedor("a", "caiu")])
def test_falha_de_provedor_vira_evento_e_termina(erro):
    eventos = ler("".join(transmitir(falhando(erro))))
    assert eventos[-1] == ("erro", {"mensagem": "Nenhum provedor conseguiu responder agora."})


def test_bug_vira_evento_generico_e_sobe():
    saida = []
    with pytest.raises(KeyError):
        for pedaco in transmitir(falhando(KeyError("C:/segredo/chave.txt"))):
            saida.append(pedaco)
    assert ler("".join(saida))[-1] == ("erro", {"mensagem": "Erro interno."})
    assert "segredo" not in "".join(saida)


def test_pela_api():
    s, metricas = servico()
    r = TestClient(criar_app(s, limitador_folgado(), metricas)).post("/perguntar/stream", json={"pergunta": "ramal?"})
    assert r.headers["content-type"].startswith("text/event-stream")
    nomes = [nome for nome, _ in ler(r.text)]
    assert nomes == ["fontes", "texto", "texto", "fim"]


def test_pela_api_com_todos_os_provedores_fora():
    s, metricas = servico([provedor("a:1", falha_antes="fora")[0]])
    r = TestClient(criar_app(s, limitador_folgado(), metricas)).post("/perguntar/stream", json={"pergunta": "ramal?"})
    assert r.status_code == 200  # o 200 ja tinha saido quando a falha aconteceu
    assert ler(r.text)[-1][0] == "erro"
