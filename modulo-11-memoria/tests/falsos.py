"""Cliente da Anthropic e embedder falsos: sem rede, sem chave, sem modelo local."""

import json
from types import SimpleNamespace as NS

import numpy as np


def uso(entrada=100, saida=20, lido=0, escrito=0):
    return NS(input_tokens=entrada, output_tokens=saida, cache_read_input_tokens=lido, cache_creation_input_tokens=escrito)


def resposta(texto="ok", stop="end_turn", **kw_uso):
    return NS(content=[NS(type="text", text=texto)], stop_reason=stop, usage=uso(**kw_uso))


class _Mensagens:
    def __init__(self, dono, nome):
        self._dono, self._nome = dono, nome

    def create(self, **kwargs):
        self._dono.chamadas.append((self._nome, kwargs))
        return self._dono.roteiro.pop(0)


class ClienteFalso:
    """Devolve as respostas do roteiro, na ordem, e guarda cada chamada: (endpoint, kwargs)."""

    def __init__(self, *roteiro):
        self.roteiro = list(roteiro)
        self.chamadas: list[tuple[str, dict]] = []
        self.messages = _Mensagens(self, "messages")
        self.beta = NS(messages=_Mensagens(self, "beta.messages"))


def json_resposta(dados: dict):
    return resposta(json.dumps(dados))


class EmbedderFalso:
    """Cada texto vira o vetor que o teste mandou (normalizado). Texto desconhecido e erro:
    assim o teste diz exatamente quem e parecido com quem."""

    def __init__(self, vetores: dict[str, list[float]]):
        self.vetores = {t: np.array(v, dtype=np.float32) / np.linalg.norm(v) for t, v in vetores.items()}
        self.consultas: list[str] = []

    def documentos(self, textos):
        return np.stack([self.vetores[t] for t in textos])

    def consulta(self, texto):
        self.consultas.append(texto)
        return self.vetores[texto]
