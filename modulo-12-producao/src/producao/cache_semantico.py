"""Cache semantico: pergunta parecida com uma ja respondida devolve a resposta guardada.

O prompt caching (modulo 11) barateia o PREFIXO, mas o modelo ainda gera a resposta inteira. Este
cache pula o modelo: zero tokens, resposta em milissegundos. O preco e o risco de devolver a
resposta de OUTRA pergunta:

  "Qual o limite de reembolso de taxi?"  x  "Qual o limite de reembolso de hotel?"

sao quase iguais para um embedder e tem respostas diferentes. Por isso o limiar e alto, e por isso
este cache serve para perguntas frequentes e estaveis, nao para tudo.

Limiar nenhum resolve numero e codigo: "a multa do contrato 2024-017" e "a multa do contrato 2024-022"
tem cosseno 0,99 no embedder do modulo 6. Por isso os numeros sao comparados a parte, e exatos.

Fica na memoria do processo: com 3 copias da API, sao 3 caches. Em producao de verdade, ele iria
para um Redis (ou para o proprio pgvector), compartilhado.
"""

import re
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


def numeros(texto: str) -> set[str]:
    """{"2024", "017"} em "contrato 2024-017". Perguntas com numeros diferentes sao perguntas diferentes."""
    return set(re.findall(r"\d+", texto))


class CacheSemantico:
    def __init__(self, embedder, limiar: float = 0.95, validade: float = 3600, relogio=time.monotonic) -> None:
        """`embedder.consulta(texto)` devolve um vetor normalizado (o do modulo 6)."""
        self._embedder = embedder
        self.limiar = limiar
        self.validade = validade  # segundos; documentos mudam, respostas velhas ficam erradas
        self._relogio = relogio
        self._entradas: list[Entrada] = []

    def guardar(self, pergunta: str, resposta: str, fontes: list[str]) -> None:
        vetor = self._embedder.consulta(pergunta)
        self._entradas.append(Entrada(pergunta, resposta, fontes, vetor, self._relogio()))

    def buscar(self, pergunta: str) -> Entrada | None:
        """A entrada mais parecida com `pergunta`, se passar do limiar e nao tiver vencido."""
        agora = self._relogio()
        # Tira as vencidas da lista (e nao so as ignora), para ela nao crescer para sempre.
        self._entradas = [e for e in self._entradas if agora - e.criada <= self.validade]
        candidatas = [e for e in self._entradas if numeros(e.pergunta) == numeros(pergunta)]
        if not candidatas:
            return None  # antes do embedding: sem candidatas, ele seria tempo jogado fora
        vetor = self._embedder.consulta(pergunta)
        nota, melhor = max(((float(e.vetor @ vetor), e) for e in candidatas), key=lambda par: par[0])
        return melhor if nota >= self.limiar else None
