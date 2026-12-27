"""Metricas de busca e de resposta.

As de busca nao usam LLM: comparam os trechos achados com as evidencias do golden.
As de resposta (precisao de contexto com o juiz, fidelidade, relevancia) recebem os vereditos
prontos, para que a conta possa ser testada sem modelo.
"""

import math

import numpy as np

from .golden import Caso


def _limpar(texto: str) -> str:
    return " ".join(texto.split())


def evidencias_achadas(caso: Caso, trechos: list) -> list[set[str]]:
    """Para cada trecho, na ordem da busca, quais evidencias do caso ele contem.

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
    """Que fracao das evidencias aparece nos k primeiros trechos?

    Exemplo: total 3, k=2, achadas [{"a"}, {"a", "b"}, {"c"}] -> 2/3.
    Responde "o modelo VAI ver o que precisa?". Nao liga para a ordem.
    """
    # Uniao de conjuntos: a mesma evidencia em dois trechos conta uma vez so.
    vistas = set().union(*achadas[:k])
    return len(vistas) / total


def rank_reciproco(relevantes: list[bool]) -> float:
    """1 / posicao do primeiro trecho relevante (a primeira posicao e 1). Nenhum: 0.

    A media disto em todas as perguntas e o MRR. Responde "quao cedo vem o primeiro acerto?".
    Bom quando uma fonte basta; cego para a segunda, a terceira...
    """
    for posicao, relevante in enumerate(relevantes, start=1):
        if relevante:
            return 1 / posicao
    return 0.0


def ndcg_em_k(relevantes: list[bool], k: int) -> float:
    """nDCG@k com relevancia binaria: a nota da ordem atual dividida pela da ordem ideal.

    Cada relevante vale 1 / log2(posicao + 1): 1 na 1a posicao; 0,63 na 2a; 0,5 na 3a.
    Cair na lista custa cada vez menos.

    Aqui o ideal e a lista que a busca devolveu, reordenada. Nao sabemos quantos trechos
    relevantes existem no corpus inteiro, entao esta nota mede so a ORDEM. Quem mede se
    faltou algo e o recall.
    """
    def dcg(lista: list[bool]) -> float:
        return sum(1 / math.log2(posicao + 1) for posicao, r in enumerate(lista[:k], start=1) if r)

    ideal = dcg(sorted(relevantes, reverse=True))  # True antes de False
    return dcg(relevantes) / ideal if ideal else 0.0


# --- Resposta (RAGAS) ---------------------------------------------------------------------

def precisao_de_contexto(uteis: list[bool]) -> float:
    """A "context precision" do RAGAS: a media da precisao@k nas posicoes com trecho util.

      - [True, False, True] -> (1/1 + 2/3) / 2 = 0.83
      - [True, True, False] -> 1.0      (lixo no fim nao pesa)

    Pune lixo ANTES do que importa. O modelo le tudo, mas o que vem primeiro pesa mais e
    o resto custa tokens.
    """
    precisoes = []
    for k, util in enumerate(uteis, start=1):
        if util:
            precisoes.append((len(precisoes) + 1) / k)  # uteis ate aqui / posicao
    return sum(precisoes) / len(precisoes) if precisoes else 0.0


# --- Ajudantes ----------------------------------------------------------------------------

def media(valores) -> float | None:
    """Media que ignora None (metrica que nao se aplica ao caso)."""
    validos = [v for v in valores if v is not None]
    return sum(validos) / len(validos) if validos else None


def similaridade_media(pergunta: np.ndarray, geradas: np.ndarray) -> float:
    """Para a relevancia da resposta: vetores ja normalizados, entao o produto
    escalar e o cosseno (modulo 3)."""
    return float(np.mean(geradas @ pergunta))


def concordancia(humano: list[bool], juiz: list[bool]) -> dict:
    """Quanto o juiz concorda com uma pessoa. O erro que mais importa e o juiz
    aprovar o que a pessoa reprovou: e assim que uma regressao passa despercebida."""
    pares = list(zip(humano, juiz, strict=True))
    return {
        "acuracia": sum(h == j for h, j in pares) / len(pares),
        "kappa": kappa_de_cohen(humano, juiz),
        "aprovou_errada": sum(j and not h for h, j in pares),
        "reprovou_certa": sum(h and not j for h, j in pares),
    }


def kappa_de_cohen(humano: list[bool], juiz: list[bool]) -> float | None:
    """Concordancia descontando o acaso: 1 = total, 0 = a de quem chuta, negativo = pior.

    Por que nao basta a acuracia: se 9 de 10 respostas sao corretas, um juiz que aprova TUDO
    acerta 90% sem ler nada. O kappa dele e 0.
    """
    pares = list(zip(humano, juiz, strict=True))
    n = len(pares)
    observada = sum(h == j for h, j in pares) / n
    p_humano, p_juiz = sum(humano) / n, sum(juiz) / n
    # Chance de os dois dizerem "certa" por acaso, mais a de os dois dizerem "errada".
    acaso = p_humano * p_juiz + (1 - p_humano) * (1 - p_juiz)
    if acaso == 1:
        return None  # os dois deram sempre o mesmo rotulo: nao ha variacao para medir
    return (observada - acaso) / (1 - acaso)
