"""Formato comum. Cada API devolve um objeto diferente; aqui tudo vira `Resposta`."""

import time
from collections.abc import Callable
from dataclasses import dataclass

# Recebe cada pedaco de texto assim que ele chega.
AoReceberTexto = Callable[[str], None]

# Teto de saida. Inclui os tokens de raciocinio (thinking), que voce paga mas nao ve.
# Um teto baixo demais pode acabar antes de aparecer qualquer texto.
MAX_TOKENS = 8000


@dataclass
class Resposta:
    provedor: str
    modelo: str
    texto: str
    tokens_entrada: int
    tokens_saida: int  # tudo que e cobrado como saida, inclusive raciocinio
    ttft_s: float | None  # time to first token: quanto tempo a tela fica parada
    total_s: float
    motivo_parada: str


class Cronometro:
    """Mede o tempo ate o primeiro texto e o tempo total."""

    def __init__(self) -> None:
        self._inicio = time.perf_counter()
        self.ttft_s: float | None = None

    def marcar_texto(self) -> None:
        """Chame a cada pedaco de texto; so o primeiro conta."""
        if self.ttft_s is None:
            self.ttft_s = self.total_s()

    def total_s(self) -> float:
        return time.perf_counter() - self._inicio
