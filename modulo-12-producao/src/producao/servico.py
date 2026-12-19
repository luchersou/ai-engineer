"""O RAG como servico: cache semantico -> busca -> geracao com fallback, soltando eventos.

Os eventos que saem, na ordem:
  Fontes([...])            de onde vem a resposta (sai antes do texto: o front ja pode mostrar)
  Texto("...") x N         a resposta, aos pedacos
  Fim(provedor, modelo, tokens, cache)

A busca e a geracao do modulo 6 (config MODULO_5), sem autocritica: autocritica precisa da resposta
inteira antes de mostrar qualquer coisa, e aqui a ideia e mostrar o primeiro pedaco o quanto antes.
"""

import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass

from opentelemetry import context as otel_context
from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode
from rag.geracao import NAO_SEI, SYSTEM, montar_conteudo

from .cache_semantico import CacheSemantico
from .metricas import Metricas
from .provedores import Provedor, Texto, Uso, gerar_com_fallback


@dataclass(frozen=True)
class Fontes:
    referencias: list[str]


@dataclass(frozen=True)
class Fim:
    provedor: str  # "cache" quando veio do cache semantico
    modelo: str
    entrada: int
    saida: int
    cache: bool


class Servico:
    def __init__(
        self,
        buscar: Callable[[str], list],  # pergunta -> trechos com .referencia e .texto
        provedores: list[Provedor],
        cache: CacheSemantico,
        metricas: Metricas,
        tracer: trace.Tracer | None = None,
    ) -> None:
        self.buscar, self.provedores, self.cache, self.metricas = buscar, provedores, cache, metricas
        self.tracer = tracer or trace.get_tracer("producao")

    def responder(self, pergunta: str) -> Iterator[Fontes | Texto | Fim]:
        """PRONTO. Guarda o contexto de trace de AGORA (o da requisicao HTTP) e devolve o gerador.

        O corpo de um gerador so roda quando alguem pede o primeiro item, e o StreamingResponse pede
        de outra thread. Se o gerador lesse o contexto atual la dentro, nao acharia o span HTTP e
        os spans dele virariam uma arvore solta. Por isso o pai vai como argumento.
        """
        return self._responder(pergunta, otel_context.get_current())

    def _responder(self, pergunta: str, pai: otel_context.Context) -> Iterator[Fontes | Texto | Fim]:
        """TODO 5: ponha spans neste metodo (ele ja funciona sem eles; os testes de trace falham).

        A arvore (ver rastreio.py):
          rag.responder        filho de `pai`; atributo rag.cache_semantico (True/False)
            rag.buscar         atributos rag.trechos (quantos) e rag.fontes (lista de referencias)
            rag.gerar          atributos gen_ai.provider.name, gen_ai.request.model,
                               gen_ai.usage.input_tokens, gen_ai.usage.output_tokens (do Uso);
                               eventos: "fallback" {provedor, motivo} a cada provedor pulado,
                               e "primeiro_token" quando sai o primeiro Texto.

        Num gerador, NAO use `with tracer.start_as_current_span(...)`: o `with` atravessaria os
        yields, e cada yield pode voltar em outra thread, com outro contexto. Use:

            raiz = self.tracer.start_span("rag.responder", context=pai)
            ctx = trace.set_span_in_context(raiz)                  # para os filhos
            busca = self.tracer.start_span("rag.buscar", context=ctx)
            ...
            busca.end()

        e feche cada span num `finally`, para fechar mesmo se der erro ou se o cliente desconectar
        (o gerador recebe GeneratorExit no yield). Se uma excecao passar por um span:
        span.record_exception(erro) e span.set_status(Status(StatusCode.ERROR)) antes de relancar.
        No cache semantico com acerto, so existe rag.responder (nao ha busca nem geracao).
        """
        acerto = self.cache.buscar(pergunta)
        if acerto is not None:
            self.metricas.cache.labels(resultado="acerto").inc()
            yield Fontes(acerto.fontes)
            yield Texto(acerto.resposta)
            yield Fim("cache", "cache", 0, 0, cache=True)
            return
        self.metricas.cache.labels(resultado="erro").inc()

        trechos = self.buscar(pergunta)
        fontes = [t.referencia for t in trechos]
        yield Fontes(fontes)

        if not trechos:  # nada achado: nao gaste uma chamada ao modelo
            yield Texto(NAO_SEI)
            yield Fim("nenhum", "nenhum", 0, 0, cache=False)
            return

        def ao_falhar(nome: str, erro: Exception) -> None:
            self.metricas.fallbacks.labels(provedor=nome).inc()

        mensagens = [{"role": "user", "content": montar_conteudo(pergunta, trechos)}]
        inicio, primeiro, partes, uso = time.perf_counter(), None, [], None
        for ev in gerar_com_fallback(self.provedores, SYSTEM, mensagens, ao_falhar):
            if isinstance(ev, Texto):
                if primeiro is None:
                    primeiro = time.perf_counter() - inicio
                partes.append(ev.texto)
                yield ev
            elif isinstance(ev, Uso):
                uso = ev

        self.metricas.registrar_resposta(uso, primeiro or 0.0)
        self.cache.guardar(pergunta, "".join(partes), fontes)
        yield Fim(uso.provedor, uso.modelo, uso.entrada, uso.saida, cache=False)
