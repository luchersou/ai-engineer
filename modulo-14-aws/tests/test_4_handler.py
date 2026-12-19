"""TODO 4: o handler da Lambda."""

import base64
import json

import pytest
from falsos import indice_pequeno

from rag_aws import handler as h
from rag_aws.bedrock import ErroProvedor, Resposta
from rag_aws.embedders import EmbedderPalavras


def ev(metodo, caminho, corpo=None, base64_=False):
    if corpo is not None and base64_:
        corpo = base64.b64encode(corpo.encode()).decode()
    return {"version": "2.0", "requestContext": {"http": {"method": metodo, "path": caminho}},
            "body": corpo, "isBase64Encoded": base64_}


def chamar(evento):
    r = h.handler(evento, None)
    assert r["headers"]["content-type"].startswith("application/json")
    return r["statusCode"], json.loads(r["body"])


@pytest.fixture
def deps():
    chamadas = []

    def gerar(system, conteudo):
        chamadas.append(conteudo)
        return Resposta("Ramal 2200 [1].", "fake", 300, 8)

    h.usar(h.Dependencias(indice_pequeno(), EmbedderPalavras(), gerar, "fake"))
    yield chamadas
    h.usar(None)


def test_pergunta(deps, capsys):
    status, corpo = chamar(ev("POST", "/perguntar", json.dumps({"pergunta": "Qual o ramal do suporte?"})))
    assert status == 200
    assert corpo["resposta"] == "Ramal 2200 [1]." and corpo["fontes"][0] == "ti-suporte.md, Atendimento"
    log = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert {"modelo", "entrada", "saida", "segundos"} <= log.keys() and log["entrada"] == 300


def test_corpo_em_base64(deps):
    status, _ = chamar(ev("POST", "/perguntar", json.dumps({"pergunta": "Qual o ramal do suporte?"}), base64_=True))
    assert status == 200


@pytest.mark.parametrize("corpo", ["nao e json", "[1, 2]", '{"outra": 1}', '{"pergunta": 5}',
                                   '{"pergunta": "   "}', json.dumps({"pergunta": "x" * 2001}), None])
def test_corpo_invalido_e_400(deps, corpo):
    status, resposta = chamar(ev("POST", "/perguntar", corpo))
    assert status == 400 and "erro" in resposta
    assert deps == []


def test_saude(deps):
    assert chamar(ev("GET", "/saude")) == (200, {"ok": True, "modelo": "fake"})


def test_rota_desconhecida_e_404_sem_carregar_nada(monkeypatch):
    h.usar(None)
    monkeypatch.delenv("INDICE", raising=False)  # se o handler montasse as dependencias, quebraria
    assert chamar(ev("GET", "/admin"))[0] == 404
    assert chamar(ev("GET", "/perguntar"))[0] == 404


def test_bedrock_fora_e_503(deps):
    def falha(system, conteudo):
        raise ErroProvedor("anthropic.claude-opus-5-5: ThrottlingException")

    h.usar(h.Dependencias(indice_pequeno(), EmbedderPalavras(), falha, "x"))
    status, corpo = chamar(ev("POST", "/perguntar", json.dumps({"pergunta": "Qual o ramal do suporte?"})))
    assert status == 503 and "Throttling" in corpo["erro"]
