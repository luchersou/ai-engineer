"""Etapa 2, chunking: texto longo vira pedacos.

Pedaco grande demais mistura assuntos, e o embedding vira uma media de tudo. Pequeno demais
perde o contexto. E ha um limite fisico: o modelo de embedding daqui le so 128 tokens
(uns 600 caracteres em portugues) e ignora o resto EM SILENCIO.
"""

from collections.abc import Callable

from .tipos import Pagina, Trecho

TAMANHO = 400  # caracteres, com folga para caber nos 128 tokens
SOBREPOSICAO = 80

SEPARADORES = ("\n\n", "\n", ". ", " ")  # do corte mais natural para o menos


def chunk_pagina(texto: str) -> list[str]:
    """PRONTO, e ruim de proposito: a pagina inteira em um chunk so."""
    return [texto]


def chunk_fixo(texto: str, tamanho: int = TAMANHO, sobreposicao: int = SOBREPOSICAO) -> list[str]:
    """Corta a cada `tamanho` caracteres, sem olhar o conteudo.

    TODO 1: implemente com uma janela deslizante.
      - Cada janela comeca `tamanho - sobreposicao` caracteres depois da anterior. Assim,
        o que ficou partido no fim de uma aparece inteiro no comeco da outra.
      - Pare quando uma janela alcancar o fim do texto. Se nao parar, o ultimo chunk sera
        so uma repeticao do final do anterior.
      - sobreposicao >= tamanho faria a janela nunca andar: levante ValueError.
      - Texto vazio devolve [].
    """
    raise NotImplementedError("TODO 1: chunk_fixo")


def chunk_recursivo(
    texto: str, tamanho: int = TAMANHO, separadores: tuple[str, ...] = SEPARADORES
) -> list[str]:
    """Corta no ponto mais natural que couber: paragrafo, linha, frase, palavra.

    TODO 2: implemente.
      1. Se o texto cabe em `tamanho`, ele e o unico chunk (texto vazio devolve []).
      2. Sem separadores sobrando, corte seco a cada `tamanho` caracteres.
      3. Divida pelo primeiro separador, mantendo-o no FIM de cada pedaco. Nada pode se
         perder: "".join(resultado) tem que ser igual ao texto original.
      4. Junte pedacos vizinhos enquanto couberem em `tamanho`.
      5. Um pedaco sozinho maior que `tamanho` volta para esta funcao com os
         separadores seguintes (separadores[1:]). Dai o nome "recursivo".

    Sem sobreposicao: como o corte cai entre frases, ela faz bem menos falta.
    """
    raise NotImplementedError("TODO 2: chunk_recursivo")


CHUNKERS: dict[str, Callable[..., list[str]]] = {
    "pagina": chunk_pagina, "fixo": chunk_fixo, "recursivo": chunk_recursivo,
}


def criar_trechos(paginas: list[Pagina], chunker: Callable[[str], list[str]]) -> list[Trecho]:
    """PRONTO. Corta pagina por pagina, para cada chunk saber de qual pagina veio.
    O preco: uma frase que continua na pagina seguinte fica partida."""
    return [
        Trecho(pedaco.strip(), p.arquivo, p.numero)
        for p in paginas
        for pedaco in chunker(p.texto)
        if pedaco.strip()
    ]
