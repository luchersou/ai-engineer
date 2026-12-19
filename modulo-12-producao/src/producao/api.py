"""A API. PRONTO.

    POST /perguntar          {"pergunta": "..."} -> JSON com a resposta inteira
    POST /perguntar/stream   {"pergunta": "..."} -> SSE, aos pedacos (TODO 6)
    GET  /metrics            para o Prometheus
    GET  /saude              para o Docker saber se a API esta de pe

Cada cliente se identifica pelo header X-Cliente (sem ele, vale o IP). E por cliente que o rate
limit conta. Numa API de verdade, seria a chave de API ou o usuario do token.
"""

import math
import os
import time
from collections.abc import Iterator

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel, Field

from .limite import Limitador
from .metricas import Metricas
from .provedores import ErroProvedor, SemProvedor, Texto
from .servico import Fim, Fontes, Servico
from .sse import transmitir


class Pergunta(BaseModel):
    pergunta: str = Field(min_length=1, max_length=2000)  # sem teto, alguem manda um livro e voce paga


def criar_app(servico: Servico, limitador: Limitador, metricas: Metricas) -> FastAPI:
    app = FastAPI(title="RAG da Rota Norte")

    @app.middleware("http")
    async def contar(request: Request, call_next):
        metricas.em_andamento.inc()
        try:
            resposta = await call_next(request)
        finally:
            metricas.em_andamento.dec()
        # A rota como foi DECLARADA ("/perguntar"), nunca a URL crua: /qualquer-coisa-aleatoria
        # viraria uma serie nova a cada requisicao (ver metricas.py, cardinalidade).
        rota = getattr(request.scope.get("route"), "path", "outra")
        metricas.requisicoes.labels(rota=rota, status=str(resposta.status_code)).inc()
        return resposta

    def limitar(request: Request) -> None:
        cliente = request.headers.get("x-cliente") or (request.client.host if request.client else "?")
        espera = limitador.tentar(cliente)
        if espera > 0:
            metricas.limitadas.inc()
            raise HTTPException(429, "Muitas perguntas. Tente de novo em instantes.",
                                headers={"Retry-After": str(math.ceil(espera))})

    def cronometrar(eventos: Iterator, rota: str) -> Iterator:
        """A latencia de um stream e ate o ULTIMO pedaco, nao ate o cabecalho HTTP sair."""
        inicio = time.perf_counter()
        try:
            yield from eventos
        finally:
            metricas.latencia.labels(rota=rota).observe(time.perf_counter() - inicio)

    @app.post("/perguntar")
    def perguntar(corpo: Pergunta, request: Request) -> dict:
        limitar(request)
        texto, fontes, fim = [], [], None
        try:
            for ev in cronometrar(servico.responder(corpo.pergunta), "/perguntar"):
                if isinstance(ev, Fontes):
                    fontes = ev.referencias
                elif isinstance(ev, Texto):
                    texto.append(ev.texto)
                elif isinstance(ev, Fim):
                    fim = ev
        except (SemProvedor, ErroProvedor):
            raise HTTPException(503, "Nenhum provedor conseguiu responder agora.")
        return {"resposta": "".join(texto), "fontes": fontes, **fim.__dict__}

    @app.post("/perguntar/stream")
    def perguntar_stream(corpo: Pergunta, request: Request) -> StreamingResponse:
        limitar(request)
        eventos = cronometrar(servico.responder(corpo.pergunta), "/perguntar/stream")
        return StreamingResponse(transmitir(eventos), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @app.get("/metrics")
    def metrics() -> Response:
        return Response(generate_latest(metricas.registro), media_type=CONTENT_TYPE_LATEST)

    @app.get("/saude")
    def saude() -> dict:
        return {"ok": True, "provedores": [p.nome for p in servico.provedores]}

    return app


def montar_real() -> FastAPI:
    """A app com tudo de verdade: busca do modulo 6, provedores do ambiente, traces."""
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    from rag.base import Embedder, Reranker, ler_documentos
    from rag.buscador import MODULO_5, Buscador

    from . import provedores
    from .cache_semantico import CacheSemantico
    from .rastreio import configurar

    tracer_provider = configurar()
    embedder = Embedder()
    buscador = Buscador(ler_documentos(), MODULO_5, embedder, Reranker())
    servico = Servico(
        buscar=lambda pergunta: buscador.buscar(pergunta, 4).trechos,
        provedores=provedores.criar(os.getenv("PROVEDORES", "anthropic:claude-opus-5-5,ollama:llama3.2")),
        cache=CacheSemantico(embedder, limiar=float(os.getenv("CACHE_LIMIAR", "0.95"))),
        metricas=(metricas := Metricas()),
        tracer=tracer_provider.get_tracer("producao"),
    )
    limitador = Limitador(capacidade=int(os.getenv("LIMITE_RAJADA", "5")), por_segundo=float(os.getenv("LIMITE_POR_SEGUNDO", "0.5")))
    app = criar_app(servico, limitador, metricas)
    FastAPIInstrumentor.instrument_app(app, tracer_provider=tracer_provider, excluded_urls="metrics,saude")
    return app


def main() -> None:
    import uvicorn

    print("Carregando documentos e modelos locais (alguns segundos)...")
    uvicorn.run(montar_real(), host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORTA", "8000")))
