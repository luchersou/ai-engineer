"""Executa o que o modelo pediu. O modelo so PEDE; quem roda e este arquivo."""

import json  # noqa: F401  (usado no TODO 2)
import logging
import time
from concurrent.futures import ThreadPoolExecutor  # noqa: F401  (usado no TODO 4)

from .ferramentas import Ferramenta

log = logging.getLogger("agente")


def executar(ferramentas: dict[str, Ferramenta], nome: str, entrada: dict) -> tuple[str, bool]:
    """Roda uma tool e devolve (conteudo, deu_erro). Nunca levanta excecao.

    TODO 2: implemente.
      - Nome que nao existe: devolva um erro dizendo quais tools existem.
      - Sucesso: chame `funcao(**entrada)`. Resultado que nao for str vira JSON
        (json.dumps com ensure_ascii=False).
      - Excecao na tool: devolva f"{type(erro).__name__}: {erro}" e True.

    Por que nao deixar a excecao subir? Porque ela mataria o agente. Como texto, ela
    volta ao modelo, que pode corrigir o argumento, tentar outra tool ou avisar o usuario.
    """
    raise NotImplementedError("TODO 2: executar")


def responder_chamada(ferramentas: dict[str, Ferramenta], chamada) -> dict:
    """PRONTO: transforma um bloco tool_use no bloco tool_result correspondente."""
    inicio = time.perf_counter()
    conteudo, deu_erro = executar(ferramentas, chamada.name, chamada.input)
    log.info("  <- %s [%.1fs]%s %s", chamada.name, time.perf_counter() - inicio,
             " ERRO" if deu_erro else "", conteudo)
    return {
        "type": "tool_result",
        "tool_use_id": chamada.id,  # liga este resultado ao pedido certo
        "content": conteudo,
        "is_error": deu_erro,
    }


def responder_todas(ferramentas: dict[str, Ferramenta], chamadas: list) -> list[dict]:
    """Um tool_result para cada tool_use, na mesma ordem.

    TODO 4: hoje roda uma de cada vez. Rode em paralelo com ThreadPoolExecutor.
      - Faca por ultimo: o agente ja funciona assim, so que mais devagar.
      - Dica: `pool.map` devolve os resultados na ordem dos pedidos.
      - Threads servem porque as tools passam o tempo esperando (rede, disco).
    """
    return [responder_chamada(ferramentas, c) for c in chamadas]
