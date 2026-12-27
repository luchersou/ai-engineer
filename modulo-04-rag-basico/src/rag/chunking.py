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
    """Ruim de proposito: a pagina inteira em um chunk so."""
    return [texto]


def chunk_fixo(texto: str, tamanho: int = TAMANHO, sobreposicao: int = SOBREPOSICAO) -> list[str]:
    """Corta a cada `tamanho` caracteres, sem olhar o conteudo.

    A sobreposicao repete o fim de um chunk no comeco do outro: o que ficou partido em um
    aparece inteiro no seguinte.
    """
    if sobreposicao >= tamanho:
        raise ValueError("a sobreposicao precisa ser menor que o tamanho, ou a janela nunca anda")
    chunks: list[str] = []
    inicio = 0
    while inicio < len(texto):
        chunks.append(texto[inicio : inicio + tamanho])
        if inicio + tamanho >= len(texto):
            break  # ja alcancou o fim; mais uma janela so repetiria o final desta
        inicio += tamanho - sobreposicao
    return chunks


def chunk_recursivo(
    texto: str, tamanho: int = TAMANHO, separadores: tuple[str, ...] = SEPARADORES
) -> list[str]:
    """Corta no ponto mais natural que couber: paragrafo, linha, frase, palavra.

    Nada se perde: "".join(resultado) e igual ao texto original. Sem sobreposicao: como o
    corte cai entre frases, ela faz bem menos falta.
    """
    if len(texto) <= tamanho:
        return [texto] if texto else []
    if not separadores:  # uma "palavra" maior que o limite: corte seco
        return [texto[i : i + tamanho] for i in range(0, len(texto), tamanho)]

    # O separador fica no FIM de cada pedaco, para o texto poder ser remontado.
    partes = texto.split(separadores[0])
    pedacos = [p + separadores[0] for p in partes[:-1]]
    if partes[-1]:
        pedacos.append(partes[-1])

    chunks: list[str] = []
    atual = ""
    for pedaco in pedacos:
        if len(atual) + len(pedaco) <= tamanho:
            atual += pedaco  # junta vizinhos enquanto couberem
            continue
        if atual:
            chunks.append(atual)
            atual = ""
        if len(pedaco) <= tamanho:
            atual = pedaco
        else:  # grande demais sozinho: tenta de novo com o proximo separador
            chunks += chunk_recursivo(pedaco, tamanho, separadores[1:])
    if atual:
        chunks.append(atual)
    return chunks


CHUNKERS: dict[str, Callable[..., list[str]]] = {
    "pagina": chunk_pagina, "fixo": chunk_fixo, "recursivo": chunk_recursivo,
}


def criar_trechos(paginas: list[Pagina], chunker: Callable[[str], list[str]]) -> list[Trecho]:
    """Corta pagina por pagina, para cada chunk saber de qual pagina veio.
    O preco: uma frase que continua na pagina seguinte fica partida."""
    return [
        Trecho(pedaco.strip(), p.arquivo, p.numero)
        for p in paginas
        for pedaco in chunker(p.texto)
        if pedaco.strip()
    ]
