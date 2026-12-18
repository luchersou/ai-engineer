"""As tools do agente. PRONTO.

Duas familias:
- Pesquisa: le, nao muda nada. Pode rodar sem pedir.
- Acao: muda o mundo (abre chamado, manda mensagem). So roda com aprovacao humana.

O "mundo" aqui e um arquivo JSONL: nenhum sistema de verdade e tocado.
"""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Literal

from langchain_core.tools import BaseTool, tool

RAIZ = Path(__file__).parents[2]
ESTADO = RAIZ / "estado"  # conversas e chamados ficam aqui (fora do git)

# Quem esta aqui passa pelo no de aprovacao. Errar esta lista e o bug mais caro do modulo:
# uma acao fora dela roda sem ninguem ver.
SENSIVEIS = frozenset({"abrir_chamado", "enviar_mensagem"})


def criar_busca(buscar: Callable[[str], list]) -> BaseTool:
    """`buscar` recebe a consulta e devolve trechos com `.referencia` e `.texto` (os do modulo 6)."""

    @tool
    def buscar_documentos(consulta: str) -> str:
        """Busca nos documentos internos da Rota Norte: manuais, beneficios, contratos, clientes,
        equipes, sistemas e codigos de erro. Use termos especificos (um nome, um codigo, um
        assunto). Para perguntas que ligam varias coisas, faca uma busca por vez."""
        trechos = buscar(consulta)
        if not trechos:
            return "Nada encontrado."
        return "\n\n".join(f"[{t.referencia}]\n{t.texto}" for t in trechos)

    return buscar_documentos


class Sistema:
    """Sistema de chamados falso. Cada acao vira uma linha em um JSONL."""

    def __init__(self, arquivo: Path = ESTADO / "acoes.jsonl") -> None:
        self.arquivo = arquivo

    def registrar(self, tipo: str, **dados) -> int:
        self.arquivo.parent.mkdir(parents=True, exist_ok=True)
        numero = len(self.listar()) + 1
        with self.arquivo.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"numero": numero, "tipo": tipo, **dados}, ensure_ascii=False) + "\n")
        return numero

    def listar(self) -> list[dict]:
        if not self.arquivo.exists():
            return []
        return [json.loads(l) for l in self.arquivo.read_text(encoding="utf-8").splitlines() if l]


def criar_acoes(sistema: Sistema) -> list[BaseTool]:
    @tool
    def abrir_chamado(equipe: str, titulo: str, descricao: str, prioridade: Literal["baixa", "media", "alta"]) -> str:
        """Abre um chamado para uma equipe de tecnologia (Atlas, Prisma ou Sentinela).
        Use so depois de confirmar nos documentos qual equipe e a responsavel."""
        numero = sistema.registrar("chamado", equipe=equipe, titulo=titulo, descricao=descricao, prioridade=prioridade)
        return f"Chamado CH-{numero:04d} aberto para a equipe {equipe}."

    @tool
    def enviar_mensagem(para: str, assunto: str, texto: str) -> str:
        """Envia uma mensagem interna para uma pessoa ou equipe."""
        numero = sistema.registrar("mensagem", para=para, assunto=assunto, texto=texto)
        return f"Mensagem {numero} enviada para {para}."

    return [abrir_chamado, enviar_mensagem]
