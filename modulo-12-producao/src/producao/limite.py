"""Rate limiting: quantas perguntas cada cliente pode fazer.

Cada pergunta custa dinheiro (tokens) e ocupa o limite de taxa da SUA conta no provedor. Um script
em loop de um cliente so derruba o servico para todos. O limite protege os outros clientes e a
sua fatura.

Algoritmo: balde de fichas (token bucket). Cada cliente tem um balde com `capacidade` fichas, que
enche `por_segundo` fichas por segundo, ate a capacidade. Cada pergunta gasta uma ficha. Balde
vazio: 429 Too Many Requests, com o header Retry-After dizendo quando tentar de novo.

  capacidade = rajada que se aceita de uma vez;  por_segundo = ritmo sustentado.
"""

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

    def tentar(self, cliente: str) -> float:
        """TODO 2: gasta uma ficha do balde de `cliente`. Devolve 0.0 se deu, ou quantos segundos
        faltam para ter uma ficha.

          - Cliente novo: balde cheio (capacidade fichas), atualizado agora.
          - Antes de gastar, encha: fichas += (agora - atualizado) * por_segundo, sem passar da
            capacidade; atualizado = agora.
          - fichas >= 1: gaste uma e devolva 0.0.
          - Senao: devolva (1 - fichas) / por_segundo. NAO gaste nada (quem foi recusado nao paga).

        Fica na memoria do processo, como o cache semantico: com varias copias da API, cada uma tem
        o seu balde, e o limite real vira capacidade x copias. Em producao, Redis de novo.
        """
        raise NotImplementedError("TODO 2: balde de fichas")
