"""Chat no terminal. PRONTO.

    uv run chat --usuario ana                # sessao nova; a memoria de longo prazo continua
    uv run chat --usuario ana --continuar    # retoma a ultima sessao (memoria de curto prazo)

Comandos dentro do chat: /memoria (o que ele sabe de voce), /esquecer (apaga), /sair.
"""

import argparse
import sys
from pathlib import Path

from .chatbot import Chatbot
from .custo import custo
from .extracao import criar_extrator, criar_resumidor
from .llm import MODELO, Recusa
from .longo import Memoria
from .sessoes import Sessoes

ESTADO = Path(__file__).parents[2] / "estado"  # fora do git


def _uso(usage) -> str:
    lido = usage.cache_read_input_tokens or 0
    escrito = usage.cache_creation_input_tokens or 0
    total = usage.input_tokens + lido + escrito
    dolares = custo(MODELO, usage)
    preco = f" | US$ {dolares:.4f}" if dolares is not None else ""
    return (f"entrada {total} (cache: {lido} lidos, {escrito} escritos, {usage.input_tokens} sem cache)"
            f" | saida {usage.output_tokens}{preco}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Chatbot da Rota Norte com memoria")
    parser.add_argument("--usuario", required=True)
    parser.add_argument("--continuar", action="store_true", help="retomar a ultima sessao")
    args = parser.parse_args()

    import anthropic
    from rag.base import Embedder

    cliente = anthropic.Anthropic()
    memoria = Memoria(ESTADO / "memoria.sqlite", Embedder())
    sessoes = Sessoes(ESTADO / "sessoes.sqlite")
    bot = Chatbot(cliente, memoria, sessoes, criar_extrator(cliente), criar_resumidor(cliente))

    sessao = (args.continuar and sessoes.ultima(args.usuario)) or sessoes.nova(args.usuario)
    print(f"Sessao {'retomada' if sessao.turnos else 'nova'} de {args.usuario} ({len(sessao.turnos)} turnos). /sair para sair.")

    while True:
        try:
            pergunta = input("\nvoce> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not pergunta:
            continue
        if pergunta == "/sair":
            break
        if pergunta == "/memoria":
            print("perfil:", memoria.perfil(args.usuario))
            print("lembrancas:", *memoria.lembrancas(args.usuario), sep="\n  - ")
            continue
        if pergunta == "/esquecer":
            memoria.esquecer(args.usuario)
            print("Apaguei tudo o que sabia sobre voce.")
            continue
        try:
            r = bot.responder(sessao, pergunta)
        except Recusa as erro:
            print(f"norte> ({erro})")
            continue
        print(f"\nnorte> {r.texto}")
        if r.compactou:
            print("  [conversa compactada: turnos antigos viraram resumo]", file=sys.stderr)
        if r.lembrancas_usadas:
            print(f"  [lembrou: {' | '.join(r.lembrancas_usadas)}]", file=sys.stderr)
        if r.aprendeu:
            print(f"  [aprendeu: {' | '.join(r.aprendeu)}]", file=sys.stderr)
        print(f"  [{_uso(r.usage)}]", file=sys.stderr)
