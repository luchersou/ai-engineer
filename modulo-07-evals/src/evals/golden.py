"""Golden dataset: perguntas com resposta conhecida."""

import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).parents[2]
DADOS = RAIZ / "dados"
GOLDEN = DADOS / "golden.json"
INFORMAL = DADOS / "golden-informal.json"  # as mesmas respostas, perguntadas com giria e pressa
RESULTADOS = RAIZ / "resultados"


@dataclass(frozen=True)
class Caso:
    id: str
    tipo: str
    pergunta: str
    resposta: str  # a referencia: o que uma resposta certa diz
    evidencias: tuple[str, ...] = ()  # trechos de texto que o contexto PRECISA ter
    arquivo: str | None = None  # se houver, a evidencia so vale vinda deste arquivo
    juntos: bool = False  # tabela: as evidencias so valem no mesmo trecho

    @property
    def tem_resposta(self) -> bool:
        return self.tipo != "sem_resposta"


def carregar_golden(caminho: Path = GOLDEN) -> list[Caso]:
    """Le e confere o dataset. Um golden com erro estraga todas as metricas sem avisar."""
    brutos = json.loads(caminho.read_text(encoding="utf-8"))
    casos = [Caso(**{**b, "evidencias": tuple(b["evidencias"])}) for b in brutos]
    repetidos = [i for i, n in Counter(c.id for c in casos).items() if n > 1]
    if repetidos:
        raise ValueError(f"ids repetidos: {repetidos}")
    for c in casos:
        if c.tem_resposta != bool(c.evidencias):
            raise ValueError(f"{c.id}: so 'sem_resposta' pode ficar sem evidencias")
    return casos


def amostrar(casos: list[Caso], por_tipo: int | None) -> list[Caso]:
    """Os primeiros N de cada tipo. Estratificada e fixa: uma rodada barata ainda cobre todos
    os tipos, e duas rodadas usam as mesmas perguntas, entao da para comparar."""
    if not por_tipo:
        return casos
    vistos: Counter = Counter()
    escolhidos = []
    for c in casos:
        if vistos[c.tipo] < por_tipo:
            escolhidos.append(c)
            vistos[c.tipo] += 1
    return escolhidos
