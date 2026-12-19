"""As metricas que o Prometheus le em /metrics.

Tres tipos:
  Counter    so cresce (requisicoes, tokens, dolares). O Grafana calcula a TAXA: rate(x[1m]).
  Histogram  distribuicao (latencia). O Grafana calcula percentis: histogram_quantile(0.95, ...).
  Gauge      sobe e desce (requisicoes em andamento).

Labels separam as series: tokens_total{provedor="anthropic", tipo="saida"}. Cada combinacao de
valores de label vira uma serie guardada para sempre. Por isso label tem que ter POUCOS valores
possiveis: provedor, modelo, rota, status. NUNCA a pergunta, o id do cliente ou o texto do erro:
com um valor novo por requisicao, o Prometheus guarda milhoes de series e cai ("explosao de
cardinalidade"). O que e de uma requisicao so vai para o trace, nao para a metrica.
"""

from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram

from .custo import custo
from .provedores import Uso

# Baldes do histograma em segundos. Escolha onde as decisoes mudam: 1 s e "rapido", 10 s e "lento".
BALDES_LATENCIA = (0.05, 0.1, 0.25, 0.5, 1, 2, 4, 8, 15, 30)


class Metricas:
    def __init__(self, registro: CollectorRegistry | None = None) -> None:
        # Um registro por app: os testes criam varias apps e nao podem somar umas nas outras.
        self.registro = registro or CollectorRegistry()
        r = self.registro
        self.requisicoes = Counter("rag_requisicoes", "Requisicoes HTTP", ["rota", "status"], registry=r)
        self.latencia = Histogram("rag_latencia_segundos", "Tempo ate a resposta completa", ["rota"], buckets=BALDES_LATENCIA, registry=r)
        self.em_andamento = Gauge("rag_em_andamento", "Requisicoes sendo atendidas agora", registry=r)
        self.primeiro_token = Histogram("rag_primeiro_token_segundos", "Tempo ate o primeiro pedaco de texto", ["provedor"], buckets=BALDES_LATENCIA, registry=r)
        self.tokens = Counter("rag_tokens", "Tokens gastos", ["provedor", "modelo", "tipo"], registry=r)
        self.dolares = Counter("rag_custo_dolares", "Custo estimado em dolares", ["provedor", "modelo"], registry=r)
        self.cache = Counter("rag_cache_semantico", "Consultas ao cache semantico", ["resultado"], registry=r)
        self.fallbacks = Counter("rag_fallbacks", "Provedores que falharam e foram pulados", ["provedor"], registry=r)
        self.limitadas = Counter("rag_limitadas", "Requisicoes recusadas pelo rate limit (429)", registry=r)

    def registrar_resposta(self, uso: Uso, segundos_primeiro_token: float) -> None:
        """TODO 4: registra uma resposta gerada por um provedor.

          - self.tokens: some uso.entrada com tipo="entrada" e uso.saida com tipo="saida",
            com labels provedor=uso.provedor, modelo=uso.modelo.
            (Counter: self.tokens.labels(provedor=..., modelo=..., tipo=...).inc(n))
          - self.dolares: some custo(uso.modelo, uso.entrada, uso.saida), labels provedor e modelo.
          - self.primeiro_token: observe segundos_primeiro_token, label provedor.
            (Histogram: .labels(provedor=...).observe(segundos))

        Por que custo e uma metrica, e nao so uma linha de log: com ela o Grafana responde
        "quanto gastamos na ultima hora, por modelo?" e dispara alerta se o gasto disparar.
        """
        raise NotImplementedError("TODO 4: metricas de uma resposta")
