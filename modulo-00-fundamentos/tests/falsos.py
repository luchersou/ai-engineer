"""Clientes falsos: imitam so o pedaco de cada SDK que o codigo usa."""

from types import SimpleNamespace as NS


class Gravador:
    """Devolve uma resposta pronta e guarda os argumentos recebidos."""

    def __init__(self, resposta):
        self.resposta = resposta
        self.kwargs = None

    def __call__(self, **kwargs):
        self.kwargs = kwargs
        return self.resposta


def cliente_openai(eventos):
    return NS(responses=NS(create=Gravador(iter(eventos))))


def cliente_gemini(eventos):
    return NS(interactions=NS(create=Gravador(iter(eventos))))


def cliente_ollama(partes):
    return NS(chat=Gravador(iter(partes)))


class _StreamAnthropic:
    def __init__(self, pedacos, final):
        self.text_stream = iter(pedacos)
        self._final = final

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def get_final_message(self):
        return self._final


def cliente_anthropic(pedacos, final):
    return NS(messages=NS(stream=Gravador(_StreamAnthropic(pedacos, final))))
