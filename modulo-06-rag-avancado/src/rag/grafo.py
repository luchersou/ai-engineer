"""GraphRAG: perguntas cuja resposta esta espalhada em varios documentos.

"Quem lidera a equipe do sistema que emite o RN-5204?" precisa de tres fatos encadeados:
RN-5204 -> Bussola -> Atlas -> Helena Duarte. Nenhum trecho se parece com a pergunta inteira.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from .base import tokenizar
from .tipos import Trecho


@dataclass(frozen=True)
class Tripla:
    origem: str
    relacao: str
    destino: str
    arquivo: str

    def __str__(self) -> str:
        return f"{self.origem} {self.relacao} {self.destino} (fonte: {self.arquivo})"


def carregar_grafo(caminho: Path) -> list[Tripla]:
    return [Tripla(**t) for t in json.loads(caminho.read_text(encoding="utf-8"))]


def encontrar_entidades(triplas: list[Tripla], pergunta: str) -> set[str]:
    """Entidades do grafo citadas pelo nome na pergunta.

    Simples e limitado: "a equipe da Helena" nao casa com "Helena Duarte". Sistemas reais
    usam um LLM ou embeddings para isso.
    """
    texto = f" {' '.join(tokenizar(pergunta))} "
    entidades = {e for t in triplas for e in (t.origem, t.destino)}
    return {e for e in entidades if f" {' '.join(tokenizar(e))} " in texto}


def vizinhanca(triplas: list[Tripla], entidades: set[str], saltos: int = 3) -> list[Tripla]:
    """As triplas alcancaveis a partir das entidades, em ate `saltos` passos (busca em largura).

    As duas direcoes importam: "Helena lidera Atlas" responde tanto "quem lidera a Atlas?"
    quanto "o que a Helena lidera?".
    """
    achadas: dict[Tripla, None] = {}  # dict guarda a ordem de descoberta e testa pertinencia rapido
    visitadas = set(entidades)
    fronteira = set(entidades)
    for _ in range(saltos):
        if not fronteira:
            break
        novas = [t for t in triplas
                 if t not in achadas and (t.origem in fronteira or t.destino in fronteira)]
        achadas.update(dict.fromkeys(novas))
        # So entidades nunca visitadas: sem isto, um ciclo faria o mesmo caminho para sempre.
        fronteira = {e for t in novas for e in (t.origem, t.destino)} - visitadas
        visitadas |= fronteira
    return list(achadas)


def buscar_no_grafo(triplas: list[Tripla], pergunta: str, saltos: int = 3) -> list[Trecho]:
    """Devolve os fatos como um trecho, para entrar no prompt como qualquer fonte."""
    entidades = encontrar_entidades(triplas, pergunta)
    if not entidades:
        return []
    fatos = vizinhanca(triplas, entidades, saltos)
    return [Trecho("\n".join(map(str, fatos)), "grafo de conhecimento")] if fatos else []
