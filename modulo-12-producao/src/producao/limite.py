"""Rate limiting: quantas perguntas cada cliente pode fazer.

Cada pergunta custa dinheiro (tokens) e ocupa o limite de taxa da SUA conta no provedor. Um script
em loop de um cliente so derruba o servico para todos. O limite protege os outros clientes e a
sua fatura.

Algoritmo: balde de fichas (token bucket). Cada cliente tem um balde com `capacidade` fichas, que
enche `por_segundo` fichas por segundo, ate a capacidade. Cada pergunta gasta uma ficha. Balde
vazio: 429 Too Many Requests, com o header Retry-After dizendo quando tentar de novo.

  capacidade = rajada que se aceita de uma vez;  por_segundo = ritmo sustentado.
"""

import threading
import time
from dataclasses import dataclass


@dataclass
class _Balde:
    fichas: float
    atualizado: float


class Limitador:
    def __init__(self, capacidade: int, por_segundo: float, relogio=time.monotonic) -> None:
        self.capacidade = capacidade
        self.por_segundo = por_segundo
        self._relogio = relogio
        self._baldes: dict[str, _Balde] = {}
        self._trava = threading.Lock()

    def tentar(self, cliente: str) -> float:
        """Gasta uma ficha de `cliente`. Devolve 0.0 se deu, ou quantos segundos faltam para ter uma.

        Fica na memoria do processo, como o cache semantico: com varias copias da API, cada uma tem o
        seu balde, e o limite real vira capacidade x copias. Em producao, um Redis compartilhado.
        """
        agora = self._relogio()
        with self._trava:  # as rotas sao `def`: o FastAPI as roda em varias threads
            balde = self._baldes.setdefault(cliente, _Balde(self.capacidade, agora))
            # Enche na hora de usar, pela conta do tempo: nao precisa de um relogio rodando em paralelo.
            balde.fichas = min(self.capacidade, balde.fichas + (agora - balde.atualizado) * self.por_segundo)
            balde.atualizado = agora
            if balde.fichas >= 1:
                balde.fichas -= 1
                return 0.0
            return (1 - balde.fichas) / self.por_segundo  # recusado nao paga: insistir nao aumenta a espera
