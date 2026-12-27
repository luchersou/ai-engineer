"""Executa o que o modelo pediu. O modelo so PEDE; quem roda e este arquivo."""

import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor

from .ferramentas import Ferramenta

log = logging.getLogger("agente")


def executar(ferramentas: dict[str, Ferramenta], nome: str, entrada: dict) -> tuple[str, bool]:
    """Roda uma tool e devolve (conteudo, deu_erro). Nunca levanta excecao.

    Uma excecao mataria o agente. Como texto, ela volta ao modelo, que pode corrigir o
    argumento, tentar outra tool ou avisar o usuario.
    """
    if nome not in ferramentas:
        return f"a tool '{nome}' nao existe. Disponiveis: {', '.join(ferramentas)}", True
    try:
        resultado = ferramentas[nome].funcao(**entrada)
        if not isinstance(resultado, str):
            resultado = json.dumps(resultado, ensure_ascii=False)
        return resultado, False
    except Exception as erro:  # qualquer falha da tool vira informacao para o modelo
        return f"{type(erro).__name__}: {erro}", True


def responder_chamada(ferramentas: dict[str, Ferramenta], chamada) -> dict:
    """Transforma um bloco tool_use no bloco tool_result correspondente."""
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
    """Um tool_result para cada tool_use, na mesma ordem, rodando em paralelo.

    Threads servem porque as tools passam o tempo esperando (rede, disco). `pool.map`
    devolve na ordem dos pedidos, mesmo que a segunda termine antes da primeira.
    """
    if not chamadas:
        return []
    # Teto: o modelo escolhe quantas tools pede, mas quem decide quantas threads abrir e voce.
    with ThreadPoolExecutor(max_workers=min(len(chamadas), 8)) as pool:
        return list(pool.map(lambda c: responder_chamada(ferramentas, c), chamadas))
