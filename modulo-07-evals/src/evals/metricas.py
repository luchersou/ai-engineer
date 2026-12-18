"""Metricas de busca e de resposta.

As de busca nao usam LLM: comparam os trechos achados com as evidencias do golden.
As de resposta (precisao de contexto com o juiz, fidelidade, relevancia) recebem os vereditos
prontos, para que a conta possa ser testada sem modelo.
"""

import numpy as np

from .golden import Caso


def _limpar(texto: str) -> str:
    return " ".join(texto.split())


def evidencias_achadas(caso: Caso, trechos: list) -> list[set[str]]:
    """PRONTO. Para cada trecho, na ordem da busca, quais evidencias do caso ele contem.

    E a ponte entre o golden (texto) e as metricas (conjuntos). Exemplo, para evidencias
    {"Atlas", "Helena"}: [set(), {"Atlas"}, {"Atlas", "Helena"}, set()].
    """
    achadas = []
    for t in trechos:
        if caso.arquivo not in (None, t.arquivo):
            achadas.append(set())
            continue
        texto = _limpar(t.texto)
        aqui = {e for e in caso.evidencias if e in texto}
        if caso.juntos and len(aqui) < len(caso.evidencias):
            aqui = set()  # numero de tabela sem o cabecalho nao serve
        achadas.append(aqui)
    return achadas


# --- Busca --------------------------------------------------------------------------------

def recall_em_k(achadas: list[set[str]], total: int, k: int) -> float:
    """TODO 1a: que fracao das evidencias aparece nos k primeiros trechos?

      - Junte as evidencias dos k primeiros (a mesma pode aparecer em dois trechos: conta uma vez).
      - Divida pelo total de evidencias do caso.
      - Exemplo: total 3, k=2, achadas [{"a"}, {"a", "b"}, {"c"}] -> 2/3.

    Responde "o modelo VAI ver o que precisa?". Nao liga para a ordem.
    """
    raise NotImplementedError("TODO 1: recall_em_k")


def rank_reciproco(relevantes: list[bool]) -> float:
    """TODO 1b: 1 / posicao do primeiro trecho relevante (a primeira posicao e 1). Nenhum: 0.

      - [False, True, True] -> 0.5      - [True] -> 1.0      - [False, False] -> 0.0

    A media disto em todas as perguntas e o MRR. Responde "quao cedo vem o primeiro acerto?".
    Bom quando uma fonte basta; cego para a segunda, a terceira...
    """
    raise NotImplementedError("TODO 1: rank_reciproco")


def ndcg_em_k(relevantes: list[bool], k: int) -> float:
    """TODO 2: nDCG@k com relevancia binaria.

      1. DCG: some 1 / log2(posicao + 1) para cada relevante nos k primeiros (posicao comeca em 1).
         Na posicao 1 vale 1; na 2, 0,63; na 3, 0,5. Cair na lista custa cada vez menos.
      2. IDCG: o DCG da mesma lista na ordem ideal (todos os relevantes primeiro).
      3. Devolva DCG / IDCG. Sem nenhum relevante: 0.0.

      - [True, False] -> 1.0      - [False, True] -> 0.63      - [False, True, True] -> ~0.69

    Aqui o ideal e a lista que a busca devolveu, reordenada. Nao sabemos quantos trechos
    relevantes existem no corpus inteiro, entao esta nota mede so a ORDEM. Quem mede se
    faltou algo e o recall.
    """
    raise NotImplementedError("TODO 2: ndcg_em_k")


# --- Resposta (RAGAS) ---------------------------------------------------------------------

def precisao_de_contexto(uteis: list[bool]) -> float:
    """TODO 3: a "context precision" do RAGAS.

      - Para cada posicao k em que uteis[k] e True, calcule a precisao@k:
        quantos uteis ate ali / k.
      - Devolva a media dessas precisoes. Nenhum util: 0.0.

      - [True, False, True] -> (1/1 + 2/3) / 2 = 0.83
      - [False, True]       -> (1/2) / 1 = 0.5
      - [True, True, False] -> 1.0      (lixo no fim nao pesa)

    Pune lixo ANTES do que importa. O modelo le tudo, mas o que vem primeiro pesa mais e
    o resto custa tokens.
    """
    raise NotImplementedError("TODO 3: precisao_de_contexto")


# --- Ajudantes ----------------------------------------------------------------------------

def media(valores) -> float | None:
    """PRONTO. Media que ignora None (metrica que nao se aplica ao caso)."""
    validos = [v for v in valores if v is not None]
    return sum(validos) / len(validos) if validos else None


def similaridade_media(pergunta: np.ndarray, geradas: np.ndarray) -> float:
    """PRONTO. Para a relevancia da resposta: vetores ja normalizados, entao o produto
    escalar e o cosseno (modulo 3)."""
    return float(np.mean(geradas @ pergunta))


def concordancia(humano: list[bool], juiz: list[bool]) -> dict:
    """PRONTO. Quanto o juiz concorda com uma pessoa. O erro que mais importa e o juiz
    aprovar o que a pessoa reprovou: e assim que uma regressao passa despercebida."""
    pares = list(zip(humano, juiz, strict=True))
    return {
        "acuracia": sum(h == j for h, j in pares) / len(pares),
        "aprovou_errada": sum(j and not h for h, j in pares),
        "reprovou_certa": sum(h and not j for h, j in pares),
    }
