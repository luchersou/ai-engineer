"""Traces com OpenTelemetry.

Metrica responde "quanto e quantas vezes" (agregado). Trace responde "o que aconteceu NESTA
requisicao": uma arvore de spans, cada um com inicio, fim e atributos.

  POST /perguntar/stream                        (span HTTP, criado pela instrumentacao do FastAPI)
    rag.responder                               (os spans daqui para baixo: servico.py)
      rag.buscar      fontes=[...], trechos=4
      rag.gerar       gen_ai.request.model=claude-opus-5-5, tokens..., eventos: fallback, primeiro_token

Os spans vao, em lote, por OTLP/HTTP para OTEL_EXPORTER_OTLP_ENDPOINT (o Jaeger do docker-compose).
Sem essa variavel, nada e exportado: o codigo roda igual, so nao manda para lugar nenhum.
"""

import os

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor


def configurar(nome_servico: str = "rag-producao") -> TracerProvider:
    provider = TracerProvider(resource=Resource.create({"service.name": nome_servico}))
    if os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"):
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))  # le o endpoint da variavel
    trace.set_tracer_provider(provider)
    return provider
