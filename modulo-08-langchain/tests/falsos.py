"""Pecas falsas. Qualquer funcao vira Runnable com RunnableLambda, entao nao precisa de API."""

from langchain_core.documents import Document
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda


def doc(texto: str, id_: str, arquivo: str = "a.md", area: str = "rh", vigente: bool = True) -> Document:
    return Document(texto, metadata={"id": id_, "arquivo": arquivo, "area": area, "vigente": vigente})


class LlmFalso(RunnableLambda):
    """Devolve as respostas na ordem e guarda as mensagens que recebeu."""

    def __init__(self, *respostas: str) -> None:
        self.recebidos: list = []
        fila = list(respostas)

        def responder(prompt):
            self.recebidos.append(prompt.to_messages())
            return AIMessage(fila.pop(0))

        super().__init__(responder)

    def with_structured_output(self, schema, method="function_calling", **_):
        self.metodo = method
        return RunnableLambda(lambda prompt: (self.recebidos.append(prompt.to_messages()), schema(perguntas=["v1", "v2", "v3", "v4"]))[1])


def buscador_falso(resultados: dict[str, list[Document]]):
    """Devolve a lista de cada texto e anota as buscas feitas."""
    buscas: list[str] = []

    def buscar(texto: str) -> list[Document]:
        buscas.append(texto)
        return resultados.get(texto, [])

    return RunnableLambda(buscar), buscas
