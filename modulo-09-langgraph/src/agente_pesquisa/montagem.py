"""Junta modelo, tools e grafos. PRONTO."""

import os

from langgraph.types import Checkpointer

from .agente import montar_agente
from .ferramentas import SENSIVEIS, Sistema, criar_acoes, criar_busca
from .supervisor import criar_decisor, montar_supervisor

MODELO = os.getenv("RAG_MODELO", "claude-opus-5-5")

_FONTES = "Cite a origem de cada fato entre colchetes, como aparece na busca: [equipes.md, Prisma]."

SYSTEM_AGENTE = f"""Voce ajuda funcionarios da Rota Norte Logistica.
- Pesquise nos documentos antes de responder ou agir. Nao use conhecimento geral sobre a empresa.
- Perguntas que ligam varias coisas (codigo -> sistema -> equipe -> pessoa) pedem uma busca por elo.
- Acoes (abrir chamado, enviar mensagem) so com os dados confirmados nos documentos. Toda acao
  passa por aprovacao humana; se for rejeitada, respeite o motivo e nao tente a mesma acao de novo.
- {_FONTES}
- Se os documentos nao responderem, diga isso. Responda em portugues, de forma curta."""

SYSTEM_PESQUISADOR = f"""Voce pesquisa nos documentos internos da Rota Norte para o supervisor.
Faca quantas buscas precisar, uma por elo, e devolva os fatos encontrados, curtos.
Diga tambem o que procurou e nao achou. {_FONTES}"""

SYSTEM_EXECUTOR = """Voce executa acoes pedidas pelo supervisor: abrir chamados e enviar mensagens.
Use exatamente os dados da tarefa, sem inventar. Toda acao passa por aprovacao humana.
Se for rejeitada, nao tente de novo: diga ao supervisor o motivo. No fim, informe o numero do registro."""


def criar_llm():
    from langchain_anthropic import ChatAnthropic

    # Sem api_key: o SDK acha a credencial sozinho (`ant auth login` funciona).
    return ChatAnthropic(model=MODELO, max_tokens=8000, effort="low")


def criar_busca_real():
    """A busca do modulo 5, pela configuracao MODULO_5 do modulo 6 (hibrida + rerank)."""
    from rag.base import Embedder, Reranker, ler_documentos
    from rag.buscador import MODULO_5, Buscador

    buscador = Buscador(ler_documentos(), MODULO_5, Embedder(), Reranker())
    return criar_busca(lambda consulta: buscador.buscar(consulta, 4).trechos)


def montar(modo: str, llm, busca, sistema: Sistema, checkpointer: Checkpointer):
    acoes = criar_acoes(sistema)
    if modo == "agente":
        return montar_agente(llm, [busca, *acoes], SENSIVEIS, SYSTEM_AGENTE, checkpointer)
    pesquisador = montar_agente(llm, [busca], SENSIVEIS, SYSTEM_PESQUISADOR, nome="pesquisador")
    executor = montar_agente(llm, acoes, SENSIVEIS, SYSTEM_EXECUTOR, nome="executor")
    return montar_supervisor(criar_decisor(llm), pesquisador, executor, checkpointer)
