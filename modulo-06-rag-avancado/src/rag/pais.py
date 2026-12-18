"""Parent-document retrieval (ou small-to-big): busca no pequeno, entrega o grande."""

from dataclasses import replace  # noqa: F401  (usado no TODO 1)

from .tipos import Trecho


def expandir_para_pais(trechos: list[Trecho], k: int) -> list[Trecho]:
    """Troca cada trecho pela secao inteira de onde ele saiu.

    TODO 1: implemente. `trechos` chega ordenado, do melhor para o pior.
      - Troque `texto` pelo `pai`: replace(trecho, texto=trecho.pai). Trecho sem pai
        (uma imagem, por exemplo) fica como esta.
      - Varios filhos da mesma secao viram UM pai so, na posicao do melhor filho.
        A mesma secao e o par (arquivo, secao).
      - Devolva no maximo k.

    Por que funciona: um trecho pequeno tem um assunto so, entao o embedding e preciso. Mas
    o modelo precisa da regra inteira, com a excecao que ficou no paragrafo seguinte.
    """
    raise NotImplementedError("TODO 1: expandir_para_pais")
