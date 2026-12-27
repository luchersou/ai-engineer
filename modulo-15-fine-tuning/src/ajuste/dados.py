"""O dataset de treino: pares (pergunta, trecho certo, trecho quase certo).

Num fine-tune pequeno, o dataset pesa mais do que o modelo e do que os hiperparametros. As duas
funcoes daqui cuidam dos dois erros que mais estragam um fine-tune sem dar erro nenhum: par errado e
pergunta de teste vazando para o treino.
"""

from dataclasses import dataclass

import numpy as np
from rag.base import BM25, tokenizar
from rag.tipos import Trecho

from .corpus import Pergunta


@dataclass(frozen=True)
class Par:
    consulta: str
    positivo: str  # texto_busca do trecho que responde
    negativo: str  # texto_busca de um trecho parecido que NAO responde (hard negative)


def limpar(texto: str) -> str:
    return " ".join(texto.split())


def contem(trecho: Trecho, pergunta: Pergunta) -> bool:
    """O trecho tem todas as evidencias da pergunta (e e do arquivo certo, se houver)?"""
    texto = limpar(trecho.texto)
    return pergunta.arquivo in (None, trecho.arquivo) and all(e in texto for e in pergunta.evidencias)


def montar_pares(perguntas: list[Pergunta], trechos: list[Trecho]) -> list[Par]:
    """Um Par por pergunta: o unico trecho com a evidencia, e o mais parecido que NAO responde.

    Por que BM25 para achar o negativo? Ele erra de um jeito diferente do embedder: acha o
    trecho que tem as mesmas palavras e outro assunto ("multa" do contrato errado). Um negativo
    aleatorio ("ferias" contra "multa") o modelo ja separa; esse nao ensina nada.

    Os dois lados usam `texto_busca` (secao + texto): e o que o embedder ve na busca.
    """
    bm25 = BM25([t.texto_busca for t in trechos])
    textos = [limpar(t.texto) for t in trechos]
    pares = []
    for p in perguntas:
        certos = [t for t in trechos if contem(t, p)]
        if len(certos) != 1:
            # Um par com o positivo errado ensina o modelo a errar, e o treino nao reclama.
            raise ValueError(f"{p.id}: a evidencia aparece em {len(certos)} trechos, precisa ser 1")
        negativo = next(
            trechos[i]
            for i in np.argsort(-bm25.pontuar(p.pergunta), kind="stable")
            # Um trecho com QUALQUER evidencia tambem responde: usa-lo como negativo ensinaria o
            # modelo a afastar uma resposta certa ("falso negativo").
            if trechos[i] is not certos[0] and not any(e in textos[i] for e in p.evidencias)
        )
        pares.append(Par(p.pergunta, certos[0].texto_busca, negativo.texto_busca))
    return pares


def checar_vazamento(
    treino: list[Pergunta], teste: list[Pergunta], limite: float = 0.5
) -> list[tuple[str, str, float]]:
    """Pares (id do treino, id do teste, similaridade) parecidos demais, do mais para o menos.

    Similaridade de Jaccard entre os conjuntos de palavras. Exemplo: "Qual a multa da Autopecas
    Sul?" e "Qual a multa por atraso da Autopecas Sul?" -> 3 palavras em comum de 4 -> 0,75.

    Se o treino tem a pergunta do teste com outras palavras, o "antes e depois" mede decoreba,
    nao aprendizado. O cli recusa treinar quando esta lista nao vem vazia.

    Jaccard so pega parafrase proxima. A versao mais forte compara embeddings, e ainda assim
    nao pega o vazamento mais comum: o TRECHO do teste aparecer no treino com outra pergunta.
    Aqui isso acontece de proposito (o corpus e pequeno), e o README discute o efeito.
    """
    # tokenizar (modulo 5) ja tira acento, caixa e palavras vazias.
    palavras = {p.id: set(tokenizar(p.pergunta)) for p in treino + teste}
    achados = []
    for a in treino:
        for b in teste:
            uniao = palavras[a.id] | palavras[b.id]
            nota = len(palavras[a.id] & palavras[b.id]) / len(uniao) if uniao else 0.0
            if nota >= limite:
                achados.append((a.id, b.id, nota))
    return sorted(achados, key=lambda achado: -achado[2])
