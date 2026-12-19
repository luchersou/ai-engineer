"""Cache semantico: pergunta parecida com uma ja respondida devolve a resposta guardada.

O prompt caching (modulo 11) barateia o PREFIXO, mas o modelo ainda gera a resposta inteira. Este
cache pula o modelo: zero tokens, resposta em milissegundos. O preco e o risco de devolver a
resposta de OUTRA pergunta:

  "Qual o limite de reembolso de taxi?"  x  "Qual o limite de reembolso de hotel?"

sao quase iguais para um embedder e tem respostas diferentes. Por isso o limiar e alto, e por isso
este cache serve para perguntas frequentes e estaveis, nao para tudo.

Fica na memoria do processo: com 3 copias da API, sao 3 caches. Em producao de verdade, ele iria
para um Redis (ou para o proprio pgvector), compartilhado.
"""

import time
from dataclasses import dataclass

import numpy as np


@dataclass
class Entrada:
    pergunta: str
    resposta: str
    fontes: list[str]
    vetor: np.ndarray
    criada: float


class CacheSemantico:
    def __init__(self, embedder, limiar: float = 0.95, validade: float = 3600, relogio=time.monotonic) -> None:
        """`embedder.consulta(texto)` devolve um vetor normalizado (o do modulo 6)."""
        self._embedder = embedder
        self.limiar = limiar
        self.validade = validade  # segundos; documentos mudam, respostas velhas ficam erradas
        self._relogio = relogio
        self._entradas: list[Entrada] = []

    def guardar(self, pergunta: str, resposta: str, fontes: list[str]) -> None:
        """PRONTO."""
        vetor = self._embedder.consulta(pergunta)
        self._entradas.append(Entrada(pergunta, resposta, fontes, vetor, self._relogio()))

    def buscar(self, pergunta: str) -> Entrada | None:
        """TODO 1: a entrada mais parecida com `pergunta`, se for parecida o bastante e nao tiver vencido.

          - Primeiro, jogue fora as vencidas: agora - entrada.criada > self.validade.
            (Remova de self._entradas, para a lista nao crescer para sempre.)
          - Sem entradas: None.
          - vetor = self._embedder.consulta(pergunta); nota de cada entrada = entrada.vetor @ vetor
          - Devolva a de maior nota, se nota >= self.limiar. Senao, None.

        Calcule o vetor da pergunta so se houver entradas: embedding custa tempo, e o caminho mais
        comum no comeco (cache vazio) nao precisa dele.
        """
        raise NotImplementedError("TODO 1: buscar no cache semantico")
