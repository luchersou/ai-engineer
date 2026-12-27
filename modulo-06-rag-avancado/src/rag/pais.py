"""Parent-document retrieval (ou small-to-big): busca no pequeno, entrega o grande."""

from dataclasses import replace

from .tipos import Trecho


def expandir_para_pais(trechos: list[Trecho], k: int) -> list[Trecho]:
    """Troca cada trecho pela secao inteira de onde ele saiu, sem repetir secoes.

    `trechos` chega do melhor para o pior; a secao fica na posicao do seu melhor filho. O k
    conta secoes, e nao filhos: cortar antes de juntar entregaria menos do que o pedido.

    Por que funciona: um trecho pequeno tem um assunto so, entao o embedding e preciso. Mas
    o modelo precisa da regra inteira, com a excecao que ficou no paragrafo seguinte.
    """
    pais: list[Trecho] = []
    vistos: set[tuple[str, str]] = set()
    for t in trechos:
        if not t.pai:  # uma imagem, por exemplo: ja e a unidade inteira
            pais.append(t)
            continue
        chave = (t.arquivo, t.secao)  # duas secoes "Pagamento" de contratos diferentes nao se misturam
        if chave not in vistos:
            vistos.add(chave)
            pais.append(replace(t, texto=t.pai))
    return pais[:k]
