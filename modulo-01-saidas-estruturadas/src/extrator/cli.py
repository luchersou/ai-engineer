"""CLI: extrai uma vaga de um arquivo, ou compara as abordagens em todos os exemplos."""

import argparse
import sys
import time
from functools import partial
from pathlib import Path

import anthropic
from pydantic import ValidationError

from . import estruturado, ingenuo
from .extrair import ExtracaoFalhou, extrair, extrair_com_retry
from .llm import RespostaInutilizavel

ABORDAGENS = {
    "ingenuo": partial(extrair, gerar=ingenuo.gerar),
    "estruturado": partial(extrair, gerar=estruturado.gerar),
    "retry": partial(extrair_com_retry, gerar=estruturado.gerar),
}


def comparar(cliente, pasta: Path, few_shot: bool) -> None:
    linha = "{:<24} {:<12} {:<12} {:>10} {:>8} {:>8} {:>8}"
    print(linha.format("arquivo", "abordagem", "resultado", "tentativas", "entrada", "saida", "tempo"))
    for arquivo in sorted(pasta.glob("*.txt")):
        texto = arquivo.read_text(encoding="utf-8")
        for nome, funcao in ABORDAGENS.items():
            inicio = time.perf_counter()
            try:
                r = funcao(cliente, texto, few_shot=few_shot)
                campos = ("ok", r.tentativas, r.tokens_entrada, r.tokens_saida)
            except NotImplementedError:
                campos = ("TODO", "-", "-", "-")
            except (ValidationError, ExtracaoFalhou):
                campos = ("invalido", "-", "-", "-")
            except RespostaInutilizavel:
                campos = ("sem resposta", "-", "-", "-")
            print(linha.format(arquivo.name, nome, *campos, f"{time.perf_counter() - inicio:.1f}s"))


def main() -> None:
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("caminho", type=Path, help="arquivo .txt, ou uma pasta para comparar tudo")
    parser.add_argument("--abordagem", choices=list(ABORDAGENS), default="ingenuo")
    parser.add_argument("--few-shot", action="store_true")
    args = parser.parse_args()
    if not args.caminho.exists():
        parser.error(f"nao existe: {args.caminho}")

    cliente = anthropic.Anthropic()
    try:
        if args.caminho.is_dir():
            comparar(cliente, args.caminho, args.few_shot)
            return
        r = ABORDAGENS[args.abordagem](
            cliente, args.caminho.read_text(encoding="utf-8"), few_shot=args.few_shot
        )
    except NotImplementedError as erro:
        sys.exit(f"Ainda falta implementar: {erro}")
    except ValidationError as erro:
        sys.exit(f"O modelo respondeu fora do contrato:\n{erro}")
    except (ExtracaoFalhou, RespostaInutilizavel, anthropic.APIError) as erro:
        sys.exit(f"{type(erro).__name__}: {erro}")
    except TypeError as erro:
        if "authentication" not in str(erro):
            raise
        sys.exit("Sem credencial da Anthropic. Rode `ant auth login` ou defina ANTHROPIC_API_KEY.")

    print(r.vaga.model_dump_json(indent=2))
    print(f"\n{r.tentativas} tentativa(s), {r.tokens_entrada} tokens de entrada, {r.tokens_saida} de saida",
          file=sys.stderr)


if __name__ == "__main__":
    main()
