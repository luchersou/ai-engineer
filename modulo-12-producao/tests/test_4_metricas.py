"""TODO 4: as metricas de uma resposta."""

import pytest
from fastapi.testclient import TestClient
from falsos import limitador_folgado, provedor, servico

from producao.api import criar_app
from producao.metricas import Metricas
from producao.provedores import Uso


def amostra(m, nome, **labels):
    return m.registro.get_sample_value(nome, labels or None)


def test_tokens_custo_e_primeiro_token():
    m = Metricas()
    m.registrar_resposta(Uso("anthropic", "claude-opus-5-5", 1000, 200), 0.8)
    m.registrar_resposta(Uso("anthropic", "claude-opus-5-5", 500, 100), 1.2)
    labels = {"provedor": "anthropic", "modelo": "claude-opus-5-5"}
    assert amostra(m, "rag_tokens_total", **labels, tipo="entrada") == 1500
    assert amostra(m, "rag_tokens_total", **labels, tipo="saida") == 300
    assert amostra(m, "rag_custo_dolares_total", **labels) == pytest.approx((1500 * 4 + 300 * 20) / 1e6)
    assert amostra(m, "rag_primeiro_token_segundos_count", provedor="anthropic") == 2
    assert amostra(m, "rag_primeiro_token_segundos_sum", provedor="anthropic") == pytest.approx(2.0)
    assert amostra(m, "rag_primeiro_token_segundos_bucket", provedor="anthropic", le="1.0") == 1


def test_modelo_local_custa_zero_mas_conta_tokens():
    m = Metricas()
    m.registrar_resposta(Uso("ollama", "llama3.2", 300, 50), 2.0)
    assert amostra(m, "rag_custo_dolares_total", provedor="ollama", modelo="llama3.2") == 0
    assert amostra(m, "rag_tokens_total", provedor="ollama", modelo="llama3.2", tipo="saida") == 50


def test_pela_api_com_fallback_e_cache():
    a, b = provedor("a:x", falha_antes="fora"), provedor("b:y")
    s, m = servico([a[0], b[0]])
    cliente = TestClient(criar_app(s, limitador_folgado(), m))
    cliente.post("/perguntar", json={"pergunta": "ramal?"})
    cliente.post("/perguntar", json={"pergunta": "ramal?"})  # a mesma: cache semantico
    texto = cliente.get("/metrics").text
    assert 'rag_tokens_total{modelo="y",provedor="b",tipo="saida"} 2.0' in texto
    assert 'rag_fallbacks_total{provedor="a:x"} 1.0' in texto
    assert 'rag_cache_semantico_total{resultado="acerto"} 1.0' in texto
