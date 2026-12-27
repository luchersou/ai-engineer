r"""Pesquisa em paralelo com Send (map-reduce).

    START -> planejar --Send--> pesquisar(pergunta 1) --+
                      \--Send--> pesquisar(pergunta 2) --+--> juntar -> END
                       \-Send--> pesquisar(pergunta 3) --+

Quando usar: a pergunta se divide em partes INDEPENDENTES ("compare o prazo dos tres clientes").
Quando nao usar: cada busca depende da anterior (codigo -> sistema -> equipe -> pessoa). Ai o
agente em ciclo, do agente.py, e o certo: nao da para buscar a equipe antes de saber o sistema.
"""

import operator
from collections.abc import Callable
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

MAX_PARTES = 5  # cada parte e um ramo: um plano com 40 partes viraria 40 buscas de uma vez


class Achado(TypedDict):
    ordem: int
    pergunta: str
    texto: str


class EstadoPesquisa(TypedDict, total=False):
    pergunta: str
    partes: list[str]
    # Os ramos escrevem na MESMA chave no mesmo passo. Sem um reducer, o LangGraph nao sabe
    # qual valor fica e da InvalidUpdateError; com operator.add, as listas se somam.
    achados: Annotated[list[Achado], operator.add]
    resposta: str


class Parte(TypedDict):
    """O que cada ramo recebe: so a sua parte, nao o estado inteiro."""

    ordem: int
    pergunta: str


def distribuir(estado: EstadoPesquisa) -> list[Send]:
    """Uma aresta condicional que devolve Sends: quantos ramos existem so se sabe na hora."""
    return [Send("pesquisar", Parte(ordem=i, pergunta=p)) for i, p in enumerate(estado["partes"])]


def montar_pesquisa_paralela(
    planejar: Callable[[str], list[str]],
    buscar: Callable[[str], str],
    juntar: Callable[[str, list[Achado]], str],
):
    """`planejar` divide a pergunta, `buscar` responde uma parte, `juntar` escreve a resposta final."""

    def no_planejar(estado: EstadoPesquisa) -> dict:
        partes = list(dict.fromkeys(planejar(estado["pergunta"])))[:MAX_PARTES]
        return {"partes": partes or [estado["pergunta"]]}  # plano vazio: pesquisa a pergunta inteira

    def no_pesquisar(parte: Parte) -> dict:
        try:
            texto = buscar(parte["pergunta"])
        except Exception as erro:  # um ramo que falha nao pode derrubar os outros
            texto = f"Erro: {erro}"
        return {"achados": [Achado(**parte, texto=texto)]}

    def no_juntar(estado: EstadoPesquisa) -> dict:
        achados = sorted(estado["achados"], key=lambda a: a["ordem"])  # na ordem do plano
        return {"resposta": juntar(estado["pergunta"], achados)}

    g = StateGraph(EstadoPesquisa)
    g.add_node("planejar", no_planejar)
    g.add_node("pesquisar", no_pesquisar)
    g.add_node("juntar", no_juntar)
    g.add_edge(START, "planejar")
    g.add_conditional_edges("planejar", distribuir, ["pesquisar"])
    g.add_edge("pesquisar", "juntar")  # "juntar" so roda quando TODOS os ramos terminarem
    g.add_edge("juntar", END)
    return g.compile()
