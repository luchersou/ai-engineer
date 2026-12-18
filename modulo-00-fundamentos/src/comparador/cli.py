"""CLI: faz a mesma pergunta a varios provedores e compara."""

import argparse
import sys

from .custo import calcular_custo
from .provedores import MODELOS, PROVEDORES
from .tipos import Resposta


def mostrar_pedaco(texto: str) -> None:
    print(texto, end="", flush=True)


def formatar_custo(r: Resposta) -> str:
    if r.provedor == "ollama":
        return "local"
    try:
        custo = calcular_custo(r.modelo, r.tokens_entrada, r.tokens_saida)
    except NotImplementedError:
        return "TODO 1"
    return "?" if custo is None else f"US$ {custo:.6f}"


def imprimir_tabela(respostas: list[Resposta]) -> None:
    linha = "{:<10} {:<22} {:>8} {:>8} {:>8} {:>8} {:>14}  {}"
    print("\n" + linha.format("provedor", "modelo", "TTFT", "total", "entrada", "saida", "custo", "parada"))
    for r in respostas:
        ttft = "-" if r.ttft_s is None else f"{r.ttft_s:.2f}s"
        print(linha.format(r.provedor, r.modelo, ttft, f"{r.total_s:.2f}s", r.tokens_entrada,
                           r.tokens_saida, formatar_custo(r), r.motivo_parada))


def main() -> None:
    # No Windows, saida redirecionada pode nao aceitar emoji vindo do modelo.
    sys.stdout.reconfigure(errors="replace")

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pergunta")
    parser.add_argument("--provedores", nargs="+", choices=list(PROVEDORES),
                        default=["anthropic", "openai", "gemini"])
    parser.add_argument("--nivel", choices=list(MODELOS), default="padrao",
                        help="'pequeno' usa os modelos baratos de cada provedor")
    args = parser.parse_args()

    respostas: list[Resposta] = []
    # Um de cada vez, de proposito: em paralelo os textos se misturariam na tela.
    for nome in args.provedores:
        provedor = PROVEDORES[nome]
        modelo = MODELOS[args.nivel][nome]
        print(f"\n=== {nome} ({modelo}) ===")
        try:
            respostas.append(provedor.gerar(provedor.criar_cliente(), args.pergunta, modelo, mostrar_pedaco))
            print()
        except Exception as erro:  # um provedor fora do ar nao pode derrubar a comparacao
            print(f"[falhou] {type(erro).__name__}: {erro}")

    if not respostas:
        sys.exit("\nNenhum provedor respondeu.")
    imprimir_tabela(respostas)


if __name__ == "__main__":
    main()
