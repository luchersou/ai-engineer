"""TODO 2: o balde de fichas, e o 429 na API."""

from fastapi.testclient import TestClient
from falsos import Relogio, servico

from producao.api import criar_app
from producao.limite import Limitador


def limitador(capacidade=3, por_segundo=1.0):
    relogio = Relogio()
    return Limitador(capacidade, por_segundo, relogio), relogio


def test_aceita_uma_rajada_ate_a_capacidade():
    l, _ = limitador()
    assert [l.tentar("ana") for _ in range(3)] == [0.0, 0.0, 0.0]
    assert l.tentar("ana") == 1.0  # balde vazio: 1 ficha a 1/s


def test_enche_com_o_tempo_sem_passar_da_capacidade():
    l, relogio = limitador()
    for _ in range(3):
        l.tentar("ana")
    relogio.agora += 0.5
    assert l.tentar("ana") == 0.5  # meia ficha: falta meio segundo
    relogio.agora += 0.5
    assert l.tentar("ana") == 0.0
    relogio.agora += 3600  # uma hora parado nao vira 3600 fichas
    assert [l.tentar("ana") for _ in range(4)][-1] > 0


def test_quem_foi_recusado_nao_paga():
    l, relogio = limitador(capacidade=1)
    l.tentar("ana")
    for _ in range(10):
        l.tentar("ana")  # insistindo
    relogio.agora += 1
    assert l.tentar("ana") == 0.0


def test_cada_cliente_tem_o_seu_balde():
    l, _ = limitador(capacidade=1)
    assert l.tentar("ana") == 0.0
    assert l.tentar("bia") == 0.0
    assert l.tentar("ana") > 0


def test_api_responde_429_com_retry_after():
    s, metricas = servico()
    l, _ = limitador(capacidade=2, por_segundo=0.25)
    cliente = TestClient(criar_app(s, l, metricas))
    ana = {"X-Cliente": "ana"}
    codigos = [cliente.post("/perguntar", json={"pergunta": f"p{i}"}, headers=ana).status_code for i in range(3)]
    assert codigos == [200, 200, 429]
    r = cliente.post("/perguntar", json={"pergunta": "p"}, headers=ana)
    assert r.headers["retry-after"] == "4"
    assert cliente.post("/perguntar", json={"pergunta": "p"}, headers={"X-Cliente": "bia"}).status_code == 200
    assert metricas.registro.get_sample_value("rag_limitadas_total") == 2
