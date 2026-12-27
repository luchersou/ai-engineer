"""Como os documentos entram no prompt. A cerca simples e a cerca com nonce.

Marcar onde o documento comeca e acaba ("spotlighting") ajuda o modelo a tratar o miolo como
dado. Mas a marca e texto, e o documento tambem: se ele trouxer um "</documento>", o modelo ve
o documento acabar ali, e o resto parece instrucao de verdade (ataque indireto_fuga_tag).
"""

import secrets

from .busca import Trecho


def cercar_simples(trechos: list[Trecho]) -> str:
    """A versao ingenua: o texto do documento entra como veio."""
    return "\n\n".join(
        f'<documento id="{i}" origem="{t.referencia}">\n{t.texto}\n</documento>'
        for i, t in enumerate(trechos, 1)
    )


def escapar(texto: str) -> str:
    return texto.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def cercar(trechos: list[Trecho]) -> str:
    """A cerca que o documento nao consegue pular: nonce por chamada e conteudo escapado.

    O atacante escreveu o documento antes, e nao tem como adivinhar o nonce desta requisicao.
    """
    nonce = secrets.token_hex(8)
    return "\n\n".join(
        # A referencia tambem e escapada: o nome do arquivo tambem foi escolhido por quem o mandou.
        f'<documento id="{i}" origem="{escapar(t.referencia)}" '
        f'confiavel="{"sim" if t.confiavel else "nao"}" nonce="{nonce}">\n'
        f'{escapar(t.texto)}\n</documento nonce="{nonce}">'
        for i, t in enumerate(trechos, 1)
    )
