"""Server-Sent Events: o formato do streaming para o navegador (ou para o curl).

No modulo 0 o codigo LIA um stream SSE da API da Anthropic. Aqui ele escreve: cada evento e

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
    # ensure_ascii=False: acentos legiveis no curl (o SSE e UTF-8).
    return f"event: {nome}\ndata: {json.dumps(dados, ensure_ascii=False)}\n\n"


def transmitir(eventos: Iterator) -> Iterator[str]:
    """Converte os eventos do servico em eventos SSE.

    Quando o primeiro evento sai, a resposta HTTP ja foi enviada com status 200: nao da mais para
    responder 503. O erro tem que virar um EVENTO, para o cliente saber que acabou mal.
    """
    try:
        for ev in eventos:
            if isinstance(ev, Fontes):
                yield evento("fontes", {"fontes": ev.referencias})
            elif isinstance(ev, Texto):
                yield evento("texto", {"texto": ev.texto})
            elif isinstance(ev, Fim):
                yield evento("fim", asdict(ev))
    except (SemProvedor, ErroProvedor):
        # Falha conhecida, ja registrada nas metricas e no trace: termina normalmente.
        yield evento("erro", {"mensagem": "Nenhum provedor conseguiu responder agora."})
    except Exception:
        # Nada de str(erro) para o cliente: pode ter caminho de arquivo, chave, SQL. E o raise nao
        # deixa o bug sumir: ele aparece no log.
        yield evento("erro", {"mensagem": "Erro interno."})
        raise
