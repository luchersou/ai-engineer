"""Pecas falsas: embedder, busca, provedores roteirizados, relogio e um servico montado com elas."""

from types import SimpleNamespace as NS

import numpy as np

from producao.cache_semantico import CacheSemantico
from producao.limite import Limitador
from producao.metricas import Metricas
from producao.provedores import ErroProvedor, Provedor, Texto, Uso
from producao.servico import Servico


class EmbedderFalso:
    """Texto conhecido vira o vetor do teste; desconhecido vira um vetor proprio, longe de todos."""

    def __init__(self, vetores: dict[str, list[float]] | None = None):
        self.vetores = {t: np.array(v, dtype=np.float32) / np.linalg.norm(v) for t, v in (vetores or {}).items()}
        self.chamadas = 0

    def consulta(self, texto):
        self.chamadas += 1
        if texto not in self.vetores:
            v = np.zeros(64, dtype=np.float32)
            v[hash(texto) % 60 + 4] = 1.0
            return v
        return self.vetores[texto]


class Relogio:
    def __init__(self, agora: float = 1000.0):
        self.agora = agora

    def __call__(self):
        return self.agora


TRECHOS = [NS(referencia="ti-suporte.md, Atendimento", texto="O suporte atende pelo ramal 2200.", imagem=None)]


def provedor(nome="falso:modelo", pedacos=("Ramal", " 2200."), falha_antes=None, falha_depois=None, erro=None):
    """Um provedor roteirizado. Guarda quantas vezes foi chamado em .chamadas."""
    estado = NS(chamadas=0)

    def gerar(system, mensagens):
        estado.chamadas += 1
        if erro:
            raise erro
        if falha_antes:
            raise ErroProvedor(nome.split(":")[0], falha_antes)
        for i, p in enumerate(pedacos):
            if falha_depois and i == 1:
                raise ErroProvedor(nome.split(":")[0], falha_depois)
            yield Texto(p)
        tipo, _, modelo = nome.partition(":")
        yield Uso(tipo, modelo, 100, len(pedacos))

    p = Provedor(nome, gerar)
    return p, estado


def servico(provedores=None, trechos=TRECHOS, tracer=None, embedder=None, cache=None):
    metricas = Metricas()
    cache = cache or CacheSemantico(embedder or EmbedderFalso())
    provs = provedores or [provedor()[0]]
    return Servico(lambda pergunta: trechos, provs, cache, metricas, tracer), metricas


def limitador_folgado():
    return Limitador(capacidade=1000, por_segundo=1000)
