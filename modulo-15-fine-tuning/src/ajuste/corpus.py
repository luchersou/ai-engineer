"""Os trechos, as perguntas de treino e as de teste. PRONTO.

Os trechos sao os do modulo 5 (secoes, 400 caracteres, sem contexto nem imagens): o que o
embedder ve na busca, sem as outras tecnicas do modulo 6 escondendo a diferenca.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from rag.base import ler_documentos
from rag.buscador import MODULO_5, criar_trechos
from rag.tipos import Trecho

RAIZ = Path(__file__).parents[2]
DADOS = RAIZ / "dados"
ESTADO = RAIZ / "estado"
GOLDEN = RAIZ.parent / "modulo-07-evals" / "dados" / "golden.json"
MODELO_BASE = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

# Fora do teste, e por que:
#   sem_resposta  nao ha trecho certo para achar
#   imagem        os trechos do modulo 5 nao tem as descricoes das imagens
#   tabela        a linha da tabela fica num trecho sem o cabecalho: nenhum embedder acerta (zero
#                 antes e depois). E problema de chunking, e fine-tune nao conserta chunking.
FORA_DO_TESTE = {"sem_resposta", "imagem", "tabela"}


@dataclass(frozen=True)
class Pergunta:
    id: str
    pergunta: str
    evidencias: tuple[str, ...]  # textos que o trecho certo PRECISA ter
    arquivo: str | None = None  # se houver, so vale trecho deste arquivo
    resposta: str = ""
    tipo: str = "treino"


def trechos() -> list[Trecho]:
    return criar_trechos(ler_documentos(), MODULO_5)


def carregar_treino(caminho: Path = DADOS / "treino.json") -> list[Pergunta]:
    brutos = json.loads(caminho.read_text(encoding="utf-8"))
    return [
        Pergunta(f"treino-{i}", b["pergunta"], (b["evidencia"],), b["arquivo"], b["resposta"])
        for i, b in enumerate(brutos, start=1)
    ]


def carregar_teste(caminho: Path = GOLDEN) -> list[Pergunta]:
    """O golden do modulo 7, menos o que o embedder nao tem como acertar."""
    brutos = json.loads(caminho.read_text(encoding="utf-8"))
    return [
        Pergunta(b["id"], b["pergunta"], tuple(b["evidencias"]), b.get("arquivo"), b["resposta"], b["tipo"])
        for b in brutos
        if b["tipo"] not in FORA_DO_TESTE
    ]
