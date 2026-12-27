"""O RAG como servico: cache semantico -> busca -> geracao com fallback, soltando eventos.

Os eventos que saem, na ordem:
  Fontes([...])            de onde vem a resposta (sai antes do texto: o front ja pode mostrar)
  Texto("...") x N         a resposta, aos pedacos
  Fim(provedor, modelo, tokens, cache)

A busca e a geracao do modulo 6 (config MODULO_5), sem autocritica: autocritica precisa da resposta
inteira antes de mostrar qualquer coisa, e aqui a ideia e mostrar o primeiro pedaco o quanto antes.
"""

import time
from collections.abc import Callable, Generator, Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from opentelemetry import context as otel_context
from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode
from rag.geracao import NAO_SEI, SYSTEM, montar_conteudo

from .cache_semantico import CacheSemantico
from .metricas import Metricas
from .provedores import ErroProvedor, Provedor, Texto, Uso, gerar_com_fallback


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


@contextmanager
def _fechar(span: trace.Span) -> Iterator[trace.Span]:
    """Fecha o span no fim, com ou sem erro, SEM torna-lo o span "atual".

    Num gerador, `with tracer.start_as_current_span(...)` atravessaria os yields, e cada yield pode
    voltar em outra thread, com outro contexto. Por isso o pai de cada span vai explicito.
    Se o cliente desconecta, o gerador recebe GeneratorExit no yield: nao e erro, mas passa aqui.
    """
    try:
        yield span
    except Exception as erro:
        span.record_exception(erro)
        span.set_status(Status(StatusCode.ERROR))
        raise
    finally:
        span.end()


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
        """Guarda o contexto de trace de AGORA (o da requisicao HTTP) e devolve o gerador.

        O corpo de um gerador so roda quando alguem pede o primeiro item, e o StreamingResponse pede
        de outra thread. Se o gerador lesse o contexto atual la dentro, nao acharia o span HTTP e
        os spans dele virariam uma arvore solta. Por isso o pai vai como argumento.
        """
        return self._responder(pergunta, otel_context.get_current())

    def _responder(self, pergunta: str, pai: otel_context.Context) -> Iterator[Fontes | Texto | Fim]:
        """O caminho inteiro, com um span por etapa (a arvore esta em rastreio.py)."""
        with _fechar(self.tracer.start_span("rag.responder", context=pai)) as raiz:
            ctx = trace.set_span_in_context(raiz)  # para os filhos

            acerto = self.cache.buscar(pergunta)
            raiz.set_attribute("rag.cache_semantico", acerto is not None)
            self.metricas.cache.labels(resultado="erro" if acerto is None else "acerto").inc()
            if acerto is not None:
                yield Fontes(acerto.fontes)
                yield Texto(acerto.resposta)
                yield Fim("cache", "cache", 0, 0, cache=True)
                return

            with _fechar(self.tracer.start_span("rag.buscar", context=ctx)) as busca:
                trechos = self.buscar(pergunta)
                fontes = [t.referencia for t in trechos]
                busca.set_attributes({"rag.trechos": len(trechos), "rag.fontes": fontes})
            yield Fontes(fontes)

            if not trechos:  # nada achado: nao gaste uma chamada ao modelo
                yield Texto(NAO_SEI)
                yield Fim("nenhum", "nenhum", 0, 0, cache=False)
                return

            partes: list[str] = []
            with _fechar(self.tracer.start_span("rag.gerar", context=ctx)) as geracao:
                uso = yield from self._gerar(pergunta, trechos, partes, geracao)

            # So chega aqui a resposta INTEIRA: erro e cliente que desconecta saem antes, pelos `with`.
            self.cache.guardar(pergunta, "".join(partes), fontes)
            yield Fim(uso.provedor, uso.modelo, uso.entrada, uso.saida, cache=False)

    def _gerar(self, pergunta: str, trechos: list, partes: list[str], span: trace.Span) -> Generator[Texto, None, Uso]:
        """Solta os Textos (guardando em `partes`) e devolve o Uso."""
        def ao_falhar(nome: str, erro: ErroProvedor) -> None:
            self.metricas.fallbacks.labels(provedor=nome).inc()
            span.add_event("fallback", {"provedor": nome, "motivo": erro.motivo})

        mensagens = [{"role": "user", "content": montar_conteudo(pergunta, trechos)}]
        inicio, primeiro, uso = time.perf_counter(), None, None
        for ev in gerar_com_fallback(self.provedores, SYSTEM, mensagens, ao_falhar):
            if isinstance(ev, Texto):
                if primeiro is None:
                    primeiro = time.perf_counter() - inicio
                    span.add_event("primeiro_token")
                partes.append(ev.texto)
                yield ev
            else:
                uso = ev
        # Os nomes gen_ai.* sao a convencao do OpenTelemetry: Langfuse e outras ferramentas os entendem.
        span.set_attributes({
            "gen_ai.provider.name": uso.provedor,
            "gen_ai.request.model": uso.modelo,
            "gen_ai.usage.input_tokens": uso.entrada,
            "gen_ai.usage.output_tokens": uso.saida,
        })
        self.metricas.registrar_resposta(uso, primeiro or 0.0)
        return uso
