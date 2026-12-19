"""TODO 3: fallback entre provedores."""

import pytest
from falsos import provedor

from producao.provedores import ErroProvedor, SemProvedor, Texto, Uso, gerar_com_fallback


def rodar(provs):
    falhas = []
    eventos = list(gerar_com_fallback([p for p, _ in provs], "sys", [], lambda nome, erro: falhas.append(nome)))
    return eventos, falhas


def test_o_primeiro_que_funciona_responde_e_os_outros_nem_sao_chamados():
    a, b = provedor("a:1"), provedor("b:1")
    eventos, falhas = rodar([a, b])
    assert eventos == [Texto("Ramal"), Texto(" 2200."), Uso("a", "1", 100, 2)]
    assert (a[1].chamadas, b[1].chamadas, falhas) == (1, 0, [])


def test_falha_antes_de_comecar_passa_para_o_proximo():
    a, b = provedor("a:1", falha_antes="fora do ar"), provedor("b:1")
    eventos, falhas = rodar([a, b])
    assert eventos[-1] == Uso("b", "1", 100, 2)
    assert falhas == ["a:1"]


def test_falha_no_meio_da_resposta_nao_emenda_outra():
    a, b = provedor("a:1", falha_depois="caiu"), provedor("b:1")
    saida = []
    with pytest.raises(ErroProvedor):
        for ev in gerar_com_fallback([a[0], b[0]], "sys", []):
            saida.append(ev)
    assert saida == [Texto("Ramal")]
    assert b[1].chamadas == 0


def test_bug_nao_e_caso_de_fallback():
    a, b = provedor("a:1", erro=KeyError("bug")), provedor("b:1")
    with pytest.raises(KeyError):
        rodar([a, b])
    assert b[1].chamadas == 0


def test_todos_falharam():
    a, b = provedor("a:1", falha_antes="sem chave"), provedor("b:1", falha_antes="desligado")
    with pytest.raises(SemProvedor) as erro:
        rodar([a, b])
    assert "a:1" in str(erro.value) and "sem chave" in str(erro.value)
    assert "b:1" in str(erro.value) and "desligado" in str(erro.value)


def test_api_responde_503_quando_ninguem_responde():
    from fastapi.testclient import TestClient
    from falsos import limitador_folgado, servico

    from producao.api import criar_app

    s, metricas = servico([provedor("a:1", falha_antes="fora")[0]])
    r = TestClient(criar_app(s, limitador_folgado(), metricas)).post("/perguntar", json={"pergunta": "ramal?"})
    assert r.status_code == 503
