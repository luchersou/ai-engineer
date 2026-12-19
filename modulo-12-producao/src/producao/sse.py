"""Server-Sent Events: o formato do streaming para o navegador (ou para o curl).

No modulo 0 voce LEU um stream SSE da API da Anthropic. Aqui a API e voce: cada evento e

    event: texto
    data: {"texto": "Segundo a fonte"}
    <linha em branco>

O `data` e uma linha so: JSON resolve, porque quebras de linha do texto viram \\n dentro da string.
"""

import json
from collections.abc import Iterator
from dataclasses import asdict

from .provedores import ErroProvedor, SemProvedor, Texto
from .servico import Fim, Fontes


def evento(nome: str, dados: dict) -> str:
    """TODO 6 (parte 1): "event: {nome}\\ndata: {json}\\n\\n". JSON com ensure_ascii=False
    (acentos legiveis no curl; o SSE e UTF-8)."""
    raise NotImplementedError("TODO 6: formato de um evento SSE")


def transmitir(eventos: Iterator) -> Iterator[str]:
    """TODO 6 (parte 2): converte os eventos do servico em eventos SSE.

      Fontes(referencias) -> evento("fontes", {"fontes": referencias})
      Texto(texto)        -> evento("texto", {"texto": texto})
      Fim(...)            -> evento("fim", asdict(fim))

    E os erros. Quando o primeiro evento sai, a resposta HTTP ja foi enviada com status 200: nao da
    mais para responder 503. O erro tem que virar um EVENTO, para o cliente saber que acabou mal:
      - SemProvedor ou ErroProvedor: evento("erro", {"mensagem": "Nenhum provedor conseguiu responder agora."})
        e termine normalmente (e falha conhecida, ja registrada nas metricas e no trace).
      - Qualquer outra excecao: evento("erro", {"mensagem": "Erro interno."}) e depois `raise`.
        Nao mande str(erro) para o cliente (pode ter caminho de arquivo, chave, SQL), e nao engula
        o bug: o raise faz ele aparecer no log e no trace.
    """
    raise NotImplementedError("TODO 6: eventos do servico -> SSE")
