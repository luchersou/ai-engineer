"""Ja passa: provedores, custo e o esqueleto da API."""

from types import SimpleNamespace as NS

import anthropic
import httpx
import pytest
from fastapi.testclient import TestClient
from falsos import TRECHOS, limitador_folgado, servico

from producao import provedores
from producao.api import criar_app
from producao.custo import custo
from producao.provedores import ErroProvedor, Texto, Uso


def mensagens():
    return [{"role": "user", "content": [{"type": "text", "text": '<fonte id="1" origem="x">\nRamal 2200.\n</fonte>'},
                                         {"type": "text", "text": "Pergunta: qual o ramal?"}]}]


def test_eco_repete_a_primeira_fonte_aos_pedacos():
    eventos = list(provedores.eco(atraso=0).gerar("sys", mensagens()))
    assert "".join(e.texto for e in eventos if isinstance(e, Texto)) == "Segundo a fonte [1]: Ramal 2200."
    assert isinstance(eventos[-1], Uso) and eventos[-1].provedor == "eco"


def test_eco_instavel_falha_quando_o_sorteio_manda():
    with pytest.raises(ErroProvedor):
        list(provedores.eco("instavel", atraso=0, sorteio=lambda: 0.1).gerar("sys", mensagens()))
    assert list(provedores.eco("instavel", atraso=0, sorteio=lambda: 0.9).gerar("sys", mensagens()))


def test_criar_pela_especificacao():
    assert [p.nome for p in provedores.criar("eco:instavel, eco:eco, ollama:llama3.2")] == ["eco:instavel", "eco:eco", "ollama:llama3.2"]


class _Stream:
    def __init__(self, pedacos, final=None, erro=None):
        self.text_stream, self._final, self._erro = iter(pedacos), final, erro

    def __enter__(self):
        if self._erro:
            raise self._erro
        return self

    def __exit__(self, *a):
        return False

    def get_final_message(self):
        return self._final


def _cliente(stream):
    chamadas = []

    def criar(**kw):
        chamadas.append(kw)
        return stream

    return NS(beta=NS(messages=NS(stream=criar))), chamadas


def test_anthropic_soma_o_cache_na_entrada_e_liga_o_fallback_do_servidor():
    final = NS(stop_reason="end_turn", usage=NS(input_tokens=10, output_tokens=5, cache_read_input_tokens=90, cache_creation_input_tokens=0))
    cliente, chamadas = _cliente(_Stream(["Ra", "mal"], final))
    eventos = list(provedores.anthropic_("claude-opus-5-5", cliente).gerar("sys", mensagens()))
    assert eventos == [Texto("Ra"), Texto("mal"), Uso("anthropic", "claude-opus-5-5", 100, 5)]
    assert chamadas[0]["fallbacks"] == "default"


def test_anthropic_limite_de_taxa_vira_erro_de_provedor():
    resposta = httpx.Response(429, request=httpx.Request("POST", "https://api.anthropic.com"))
    cliente, _ = _cliente(_Stream([], erro=anthropic.RateLimitError("devagar", response=resposta, body=None)))
    with pytest.raises(ErroProvedor, match="RateLimitError"):
        list(provedores.anthropic_("claude-haiku-5-5", cliente).gerar("sys", mensagens()))


def test_anthropic_pedido_invalido_nao_e_caso_de_fallback():
    resposta = httpx.Response(400, request=httpx.Request("POST", "https://api.anthropic.com"))
    cliente, _ = _cliente(_Stream([], erro=anthropic.BadRequestError("errado", response=resposta, body=None)))
    with pytest.raises(anthropic.BadRequestError):
        list(provedores.anthropic_("claude-haiku-5-5", cliente).gerar("sys", mensagens()))


def test_custo():
    assert custo("claude-opus-5-5", 1_000_000, 0) == 4.0
    assert custo("llama3.2", 1_000_000, 1_000_000) == 0.0


def app():
    s, metricas = servico()
    return TestClient(criar_app(s, limitador_folgado(), metricas))


def test_saude_e_metricas_de_pe():
    cliente = app()
    assert cliente.get("/saude").json() == {"ok": True, "provedores": ["falso:modelo"]}
    texto = cliente.get("/metrics").text
    assert "# TYPE rag_requisicoes_total counter" in texto and "# TYPE rag_latencia_segundos histogram" in texto


def test_pergunta_vazia_ou_gigante_e_422():
    cliente = app()
    assert cliente.post("/perguntar", json={"pergunta": ""}).status_code == 422
    assert cliente.post("/perguntar", json={"pergunta": "x" * 2001}).status_code == 422


def test_rota_nas_metricas_e_a_declarada_nao_a_url():
    cliente = app()
    cliente.get("/nao-existe-123")
    cliente.get("/saude")
    texto = cliente.get("/metrics").text
    assert 'rota="outra",status="404"' in texto and 'rota="/saude",status="200"' in texto
    assert "nao-existe-123" not in texto
