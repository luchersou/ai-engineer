"""Cliente falso: devolve respostas prontas, na ordem, e guarda o que foi pedido."""

import copy
import json
from types import SimpleNamespace as NS

VAGA = {
    "titulo": "Dev Backend", "empresa": "Acme", "senioridade": "pleno", "modalidade": "remoto",
    "salario_min": 8000, "salario_max": 10000, "tecnologias": ["Python"],
}


def vaga_json(**mudancas) -> str:
    return json.dumps({**VAGA, **mudancas})


class ClienteFalso:
    def __init__(self, *textos: str, stop_reason: str = "end_turn"):
        self._textos = list(textos)
        self._stop_reason = stop_reason
        self.pedidos: list[dict] = []
        self.messages = NS(create=self._create)

    def _create(self, **kwargs):
        # Copia: se o codigo reusar a mesma lista de mensagens, o historico nao muda depois.
        self.pedidos.append(copy.deepcopy(kwargs))
        return NS(
            content=[NS(type="text", text=self._textos.pop(0))],
            stop_reason=self._stop_reason,
            usage=NS(input_tokens=100, output_tokens=20),
        )
