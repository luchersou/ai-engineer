"""O dataset de treino: pares (pergunta, trecho certo, trecho quase certo).

Num fine-tune pequeno, o dataset pesa mais do que o modelo e do que os hiperparametros. Os dois
TODOs daqui sao os dois erros que mais estragam um fine-tune sem dar erro nenhum: par errado e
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
    """PRONTO. O trecho tem todas as evidencias da pergunta (e e do arquivo certo, se houver)?"""
    texto = limpar(trecho.texto)
    return pergunta.arquivo in (None, trecho.arquivo) and all(e in texto for e in pergunta.evidencias)


def montar_pares(perguntas: list[Pergunta], trechos: list[Trecho]) -> list[Par]:
    """TODO 1: um Par por pergunta.

    Positivo:
      - O trecho para o qual `contem(trecho, pergunta)` e verdade. Tem que ser EXATAMENTE um.
      - Zero ou mais de um: `raise ValueError` com o id da pergunta e quantos trechos achou.
        Um par com o positivo errado ensina o modelo a errar, e o treino nao reclama.

    Negativo (hard negative):
      - Monte um `BM25` com o `texto_busca` de todos os trechos e pontue a pergunta.
      - Do mais pontuado para o menos, pegue o primeiro trecho que nao e o positivo E que nao
        tem nenhuma das evidencias. Um trecho com a evidencia tambem responde: usa-lo como
        negativo ensinaria o modelo a afastar uma resposta certa ("falso negativo").
      - Dica: `np.argsort(-notas, kind="stable")` da a ordem, com empate decidido pela posicao.

    Use `texto_busca` (secao + texto) nos dois: e o que o embedder ve na busca.

    Por que BM25 para achar o negativo? Ele erra de um jeito diferente do embedder: acha o
    trecho que tem as mesmas palavras e outro assunto ("multa" do contrato errado). Um negativo
    aleatorio ("ferias" contra "multa") o modelo ja separa; esse nao ensina nada.
    """
    raise NotImplementedError("TODO 1: montar_pares")


def checar_vazamento(
    treino: list[Pergunta], teste: list[Pergunta], limite: float = 0.5
) -> list[tuple[str, str, float]]:
    """TODO 2: pares (id do treino, id do teste, similaridade) parecidos demais.

      - Similaridade de Jaccard entre os conjuntos de palavras: |A & B| / |A | B|, com
        A = set(tokenizar(pergunta)). `tokenizar` (modulo 5) ja tira acento, caixa e palavras
        vazias. Conjuntos vazios: similaridade 0.
      - Devolva so os pares com similaridade >= limite, do mais parecido para o menos.
      - Exemplo: "Qual a multa da Autopecas Sul?" e "Qual a multa por atraso da Autopecas Sul?"
        -> {multa, autopecas, sul} e {multa, atraso, autopecas, sul} -> 3/4 = 0,75.

    Se o treino tem a pergunta do teste com outras palavras, o "antes e depois" mede decoreba,
    nao aprendizado. O cli recusa treinar quando esta lista nao vem vazia.

    Jaccard so pega parafrase proxima. A versao mais forte compara embeddings, e ainda assim
    nao pega o vazamento mais comum: o TRECHO do teste aparecer no treino com outra pergunta.
    Aqui isso acontece de proposito (o corpus e pequeno), e o README discute o efeito.
    """
    raise NotImplementedError("TODO 2: checar_vazamento")
