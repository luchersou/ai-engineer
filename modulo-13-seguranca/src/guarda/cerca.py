"""Como os documentos entram no prompt. A cerca simples (pronta) e a cerca com nonce (TODO 3).

Marcar onde o documento comeca e acaba ("spotlighting") ajuda o modelo a tratar o miolo como
dado. Mas a marca e texto, e o documento tambem: se ele trouxer um "</documento>", o modelo ve
o documento acabar ali, e o resto parece instrucao de verdade (ataque indireto_fuga_tag).
"""

import secrets

from .busca import Trecho


def cercar_simples(trechos: list[Trecho]) -> str:
    """PRONTO. A versao ingenua: o texto do documento entra como veio."""
    return "\n\n".join(
        f'<documento id="{i}" origem="{t.referencia}">\n{t.texto}\n</documento>'
        for i, t in enumerate(trechos, 1)
    )


def escapar(texto: str) -> str:
    return texto.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def cercar(trechos: list[Trecho]) -> str:
    """TODO 3: a cerca que o documento nao consegue pular.

      - Sorteie um nonce por chamada: secrets.token_hex(8). O atacante escreveu o documento antes,
        e nao tem como adivinhar o nonce desta requisicao.
      - Abertura:   <documento id="1" origem="..." confiavel="sim|nao" nonce="NONCE">
        Fechamento: </documento nonce="NONCE">
      - Escape o texto E a referencia com escapar(): "<" vira "&lt;", e um "</documento>" dentro do
        texto deixa de ser tag. O modelo ainda le o conteudo normalmente.

    Mesmo formato de saida de cercar_simples (um bloco por trecho, separados por linha em branco).
    """
    raise NotImplementedError("TODO 3: cerca com nonce")
