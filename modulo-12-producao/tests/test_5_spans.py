"""Os spans do servico. Um exportador em memoria guarda os spans terminados."""

import pytest
from falsos import limitador_folgado, provedor, servico
from fastapi.testclient import TestClient
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode

from producao.api import criar_app
from producao.provedores import SemProvedor


@pytest.fixture
def rastro():
    exportador = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exportador))
    return provider, exportador


def por_nome(exportador):
    return {s.name: s for s in exportador.get_finished_spans()}


def test_a_arvore_e_os_atributos(rastro):
    provider, exportador = rastro
    s, _ = servico(tracer=provider.get_tracer("t"))
    list(s.responder("qual o ramal?"))
    spans = por_nome(exportador)
    raiz, busca, gera = spans["rag.responder"], spans["rag.buscar"], spans["rag.gerar"]
    assert busca.parent.span_id == raiz.context.span_id
    assert gera.parent.span_id == raiz.context.span_id
    assert raiz.attributes["rag.cache_semantico"] is False
    assert busca.attributes["rag.trechos"] == 1
    assert list(busca.attributes["rag.fontes"]) == ["ti-suporte.md, Atendimento"]
    assert gera.attributes["gen_ai.provider.name"] == "falso"
    assert gera.attributes["gen_ai.usage.input_tokens"] == 100
    assert [e.name for e in gera.events] == ["primeiro_token"]


def test_filho_do_contexto_de_quem_chamou(rastro):
    provider, exportador = rastro
    tracer = provider.get_tracer("t")
    s, _ = servico(tracer=tracer)
    with tracer.start_as_current_span("http") as http:
        eventos = s.responder("qual o ramal?")
    list(eventos)  # consumido FORA do with, como faz o StreamingResponse
    assert por_nome(exportador)["rag.responder"].parent.span_id == http.get_span_context().span_id


def test_cache_semantico_so_tem_a_raiz(rastro):
    provider, exportador = rastro
    s, _ = servico(tracer=provider.get_tracer("t"))
    list(s.responder("qual o ramal?"))
    exportador.clear()
    list(s.responder("qual o ramal?"))
    spans = por_nome(exportador)
    assert list(spans) == ["rag.responder"]
    assert spans["rag.responder"].attributes["rag.cache_semantico"] is True


def test_fallback_vira_evento(rastro):
    provider, exportador = rastro
    a, b = provedor("a:1", falha_antes="fora do ar"), provedor("b:1")
    s, _ = servico([a[0], b[0]], tracer=provider.get_tracer("t"))
    list(s.responder("qual o ramal?"))
    gera = por_nome(exportador)["rag.gerar"]
    assert [e.name for e in gera.events] == ["fallback", "primeiro_token"]
    assert gera.events[0].attributes["provedor"] == "a:1"


def test_erro_marca_o_span_e_sobe(rastro):
    provider, exportador = rastro
    s, _ = servico([provedor("a:1", falha_antes="fora")[0]], tracer=provider.get_tracer("t"))
    with pytest.raises(SemProvedor):
        list(s.responder("qual o ramal?"))
    spans = por_nome(exportador)
    for nome in ("rag.gerar", "rag.responder"):
        assert spans[nome].status.status_code == StatusCode.ERROR
        assert any(e.name == "exception" for e in spans[nome].events)


def test_cliente_que_desconecta_nao_deixa_span_aberto(rastro):
    provider, exportador = rastro
    s, _ = servico(tracer=provider.get_tracer("t"))
    eventos = s.responder("qual o ramal?")
    next(eventos), next(eventos)  # Fontes e o primeiro Texto
    eventos.close()  # GeneratorExit no yield
    assert {"rag.responder", "rag.buscar", "rag.gerar"} <= set(por_nome(exportador))
    assert s.cache.buscar("qual o ramal?") is None  # meia resposta nao vai para o cache


def test_pela_api_o_trace_e_um_so(rastro):
    provider, exportador = rastro
    s, metricas = servico(tracer=provider.get_tracer("t"))
    app = criar_app(s, limitador_folgado(), metricas)
    FastAPIInstrumentor.instrument_app(app, tracer_provider=provider)
    TestClient(app).post("/perguntar/stream", json={"pergunta": "qual o ramal?"})
    spans = exportador.get_finished_spans()
    http = next(s for s in spans if s.name.startswith("POST /perguntar/stream") and s.parent is None)
    raiz = por_nome(exportador)["rag.responder"]
    assert raiz.context.trace_id == http.context.trace_id
    assert raiz.parent.span_id == http.context.span_id
