"""Agentic RAG: em vez de um pipeline fixo, o modelo decide o que buscar e quando parar."""

from collections.abc import Callable
from dataclasses import dataclass

from .geracao import REGRAS, formatar_fonte
from .llm import chamar, texto_de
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
    """Numera as fontes ao longo de TODAS as buscas.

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
    """O loop do modulo 2, com duas diferencas: as fontes tem numeracao unica entre as buscas,
    e o ultimo passo obriga a responder com o que ha, em vez de terminar em erro."""
    fontes = Fontes()
    buscas: list[tuple[str, str]] = []
    mensagens: list[dict] = [{"role": "user", "content": pergunta}]

    def executar(chamada) -> dict:
        resultado = {"type": "tool_result", "tool_use_id": chamada.id}
        try:
            if chamada.name not in ferramentas:
                raise ValueError(f"tool desconhecida: {chamada.name}. Use: {', '.join(ferramentas)}")
            consulta = chamada.input["consulta"]
            buscas.append((chamada.name, consulta))
            return {**resultado, "content": fontes.registrar(ferramentas[chamada.name](consulta))}
        except Exception as erro:  # volta como texto, para o modelo tentar outro caminho
            return {**resultado, "content": f"{type(erro).__name__}: {erro}", "is_error": True}

    for passo in range(1, max_passos + 1):
        extras = {"tool_choice": {"type": "none"}} if passo == max_passos else {}
        r = chamar(cliente, system=SYSTEM, mensagens=mensagens, tools=TOOLS, **extras)
        chamadas = [b for b in r.content if b.type == "tool_use"]
        if not chamadas:
            break
        mensagens.append({"role": "assistant", "content": r.content})
        # Uma de cada vez: a numeracao das fontes depende da ordem.
        mensagens.append({"role": "user", "content": [executar(c) for c in chamadas]})
    return RespostaAgente(texto_de(r), fontes.trechos, buscas)
