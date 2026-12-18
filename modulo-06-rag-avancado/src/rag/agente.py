"""Agentic RAG: em vez de um pipeline fixo, o modelo decide o que buscar e quando parar."""

from collections.abc import Callable
from dataclasses import dataclass

from .geracao import REGRAS, formatar_fonte
from .llm import chamar, texto_de  # noqa: F401  (usado no TODO 6)
from .preparo import bloco_de_imagem
from .tipos import Trecho

SYSTEM = f"""Voce responde perguntas sobre os documentos internos de uma empresa, usando tools de busca.

- Divida perguntas compostas em buscas menores, uma por assunto.
- Se um resultado nao ajudar, tente outras palavras antes de desistir.
- Pare de buscar assim que tiver o suficiente.

{REGRAS}"""


def _tool(nome: str, descricao: str) -> dict:
    return {
        "name": nome,
        "description": descricao,
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {"consulta": {"type": "string"}},
            "required": ["consulta"],
            "additionalProperties": False,
        },
    }


TOOLS = [
    _tool(
        "buscar_documentos",
        "Busca por significado e por palavra em manuais, contratos, politicas, relatorios e imagens. "
        "Devolve as secoes mais relevantes, ou um aviso se nao houver nada. Faca uma pergunta por vez.",
    ),
    _tool(
        "consultar_grafo",
        "Devolve as relacoes conhecidas de uma entidade: pessoas, equipes, sistemas, clientes, contratos "
        "e codigos de erro. Use para 'quem cuida de', 'quem lidera', 'a quem pertence'. "
        "A consulta deve conter o nome exato da entidade, ex.: 'RN-5204'.",
    ),
]


class Fontes:
    """PRONTO. Numera as fontes ao longo de TODAS as buscas.

    Se cada busca comecasse do [1], a citacao [1] da resposta final seria ambigua.
    """

    def __init__(self) -> None:
        self.trechos: list[Trecho] = []

    def registrar(self, novos: list[Trecho]) -> list[dict]:
        """Devolve os blocos para o `content` do tool_result."""
        if not novos:
            return [{"type": "text", "text": "Nada relevante encontrado."}]
        blocos: list[dict] = []
        for t in novos:
            if t not in self.trechos:
                self.trechos.append(t)
            blocos.append({"type": "text", "text": formatar_fonte(self.trechos.index(t) + 1, t)})
            if t.imagem:
                blocos.append(bloco_de_imagem(t.imagem))
        return blocos


@dataclass
class RespostaAgente:
    texto: str
    trechos: list[Trecho]
    buscas: list[tuple[str, str]]  # (tool, consulta), na ordem


def rodar_agente(
    cliente, ferramentas: dict[str, Callable[[str], list[Trecho]]], pergunta: str, max_passos: int = 6
) -> RespostaAgente:
    """TODO 6: o loop do modulo 2, com duas diferencas.

    Use chamar(cliente, system=SYSTEM, mensagens=mensagens, tools=TOOLS).

      1. Os resultados passam por uma UNICA instancia de Fontes, e o `content` do tool_result
         e o que fontes.registrar(...) devolve. Anote cada busca em `buscas`.
      2. No ultimo passo permitido, acrescente tool_choice={"type": "none"}: o modelo e
         obrigado a responder com o que ja tem, em vez de o usuario receber um erro.

    Lembre do modulo 2: o `content` inteiro da resposta volta para as mensagens, e todos os
    tool_result vao em uma mensagem so. Tool desconhecida ou que falhou devolve um
    tool_result com is_error True e a explicacao em texto.
    """
    raise NotImplementedError("TODO 6: rodar_agente")
