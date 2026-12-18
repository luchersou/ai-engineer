"""Melhorar a pergunta antes de buscar: reescrita, multi-query e HyDE.

Atencao: `fundir` e uma solucao do TODO 4 do modulo 5 (RRF).
"""

from collections import defaultdict

from langchain_core.documents import Document
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables import Runnable
from pydantic import BaseModel, Field


# --- Reescrita com historico: PRONTO ------------------------------------------------------

REESCRITA = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Reescreva a ultima pergunta do usuario para que ela seja entendida sem a conversa. "
            "Nao responda a pergunta. Se ela ja e clara sozinha, devolva-a igual. Devolva so a pergunta.",
        ),
        MessagesPlaceholder("historico"),  # a conversa entra aqui, como mensagens de verdade
        ("human", "Ultima pergunta: {pergunta}"),
    ]
)


def cadeia_reescrita(llm: Runnable) -> Runnable:
    """{"historico": [mensagens], "pergunta": str} -> str"""
    return REESCRITA | llm | StrOutputParser()


# --- Multi-query com saida estruturada: PRONTO ---------------------------------------------

class Variacoes(BaseModel):
    """Outras formas de fazer a mesma pergunta."""

    perguntas: list[str] = Field(description="3 formas diferentes, com termos formais de manual")


VARIACOES = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Escreva 3 formas diferentes de fazer a mesma pergunta, para buscar em documentos internos "
            "de uma empresa. Varie o vocabulario e use termos formais, de manual.",
        ),
        ("human", "{pergunta}"),
    ]
)


def cadeia_variacoes(llm) -> Runnable:
    """str -> list[str]

    with_structured_output e o modulo 1 em uma linha: o modelo devolve um Variacoes ja
    validado pelo Pydantic. method="json_schema" usa a saida estruturada nativa da API
    (o padrao do ChatAnthropic, "function_calling", finge que o schema e uma tool).
    """
    return (
        {"pergunta": lambda p: p}
        | VARIACOES
        | llm.with_structured_output(Variacoes, method="json_schema")
        | (lambda v: v.perguntas[:3])
    )


HYDE = ChatPromptTemplate.from_messages(
    [
        ("system", "Escreva um paragrafo curto de um manual interno de empresa que responderia a pergunta. "
                   "Pode inventar os detalhes."),
        ("human", "{pergunta}"),
    ]
)


def cadeia_hyde(llm: Runnable) -> Runnable:
    """str -> list[str], com um texto so: o paragrafo inventado. Lista, para encaixar no
    mesmo lugar que cadeia_variacoes."""
    return {"pergunta": lambda p: p} | HYDE | llm | StrOutputParser() | (lambda t: [t.strip()])


def fundir(listas: list[list[Document]], k: int = 60) -> list[Document]:
    """PRONTO. RRF pelo metadata["id"]."""
    notas: dict[str, float] = defaultdict(float)
    primeiro: dict[str, Document] = {}
    for lista in listas:
        for posicao, d in enumerate(lista, start=1):
            notas[d.metadata["id"]] += 1 / (k + posicao)
            primeiro.setdefault(d.metadata["id"], d)
    return [primeiro[i] for i in sorted(notas, key=lambda i: -notas[i])]


def montar_multi_query(buscador: Runnable, gerar: Runnable, k: int = 10) -> Runnable:
    """TODO 6: str -> list[Document]. Busca com a pergunta e com as variacoes, e junta.

      1. textos = a pergunta ORIGINAL primeiro, depois gerar.invoke(pergunta), sem repetidos.
         A original sempre entra: se o modelo entendeu errado, ela segura o resultado.
      2. listas = buscador.batch(textos). batch roda as buscas em paralelo (threads), sem
         voce escrever nada de concorrencia.
      3. Devolva fundir(listas)[:k].
      4. Embrulhe tudo em um RunnableLambda, para o resultado encaixar com | como qualquer
         outra etapa.

    `gerar` pode ser cadeia_variacoes(llm) ou cadeia_hyde(llm): por isso as duas devolvem lista.
    """
    raise NotImplementedError("TODO 6: montar_multi_query")
