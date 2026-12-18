"""CLI do agente."""

import argparse
import json
import logging
import sys

import anthropic

from .ferramentas import FERRAMENTAS
from .loop import AgenteParou, LimiteDePassos, chamar_modelo, rodar_agente


def um_passo(cliente, pergunta: str) -> None:
    """Uma chamada so, sem executar nada: mostra que o modelo apenas PEDE a tool."""
    r = chamar_modelo(cliente, [{"role": "user", "content": pergunta}], FERRAMENTAS)
    print(f"stop_reason: {r.stop_reason}\n")
    for bloco in r.content:
        if bloco.type == "tool_use":
            print(f"[tool_use] id={bloco.id}\n  {bloco.name}({json.dumps(bloco.input, ensure_ascii=False)})")
        elif bloco.type == "text":
            print(f"[text] {bloco.text}")
        else:
            print(f"[{bloco.type}]")


def main() -> None:
    sys.stdout.reconfigure(errors="replace")
    sys.stderr.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pergunta")
    parser.add_argument("--um-passo", action="store_true", help="mostra o pedido do modelo e para")
    parser.add_argument("--max-passos", type=int, default=10)
    args = parser.parse_args()

    logging.basicConfig(format="%(message)s")
    logging.getLogger("agente").setLevel(logging.INFO)
    cliente = anthropic.Anthropic()
    try:
        if args.um_passo:
            um_passo(cliente, args.pergunta)
            return
        r = rodar_agente(cliente, args.pergunta, FERRAMENTAS, args.max_passos)
    except NotImplementedError as erro:
        sys.exit(f"Ainda falta implementar: {erro}")
    except (AgenteParou, LimiteDePassos, anthropic.APIError) as erro:
        sys.exit(f"{type(erro).__name__}: {erro}")
    except TypeError as erro:
        if "authentication" not in str(erro):
            raise
        sys.exit("Sem credencial da Anthropic. Rode `ant auth login` ou defina ANTHROPIC_API_KEY.")

    print(f"\n{r.texto}\n")
    print(f"{r.passos} passo(s), {r.tokens_entrada} tokens de entrada, {r.tokens_saida} de saida", file=sys.stderr)


if __name__ == "__main__":
    main()
