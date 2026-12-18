"""Modelo falso: devolve um roteiro de JSONs e guarda o que recebeu."""

import copy
import json
from types import SimpleNamespace as NS

import numpy as np


class ClienteFalso:
    """Cada item do roteiro e um dict (vira JSON) ou um texto."""

    def __init__(self, *roteiro):
        self._roteiro = list(roteiro)
        self.pedidos = []
        self.messages = NS(create=self._create)

    def _create(self, **kwargs):
        self.pedidos.append(copy.deepcopy(kwargs))
        item = self._roteiro.pop(0)
        texto = item if isinstance(item, str) else json.dumps(item)
        return NS(content=[NS(type="text", text=texto)], stop_reason="end_turn",
                  usage=NS(input_tokens=10, output_tokens=2))


class EmbedderFalso:
    """Todo texto vira o mesmo vetor: similaridade sempre 1."""

    def consulta(self, texto):
        return np.array([1.0, 0.0])

    def documentos(self, textos):
        return np.array([[1.0, 0.0]] * len(textos))
