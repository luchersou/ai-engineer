"""Efeito de temperature e top_p. A simulacao roda sem chave e sem internet.

Uso:
    uv run python experimentos/2_sampling.py
    uv run python experimentos/2_sampling.py --ollama llama3.2   # modelo de verdade
"""

import argparse

from comparador.sampling import aplicar_top_p, softmax

# Notas inventadas para completar "O ceu esta ..."
LOGITS = {"azul": 4.0, "nublado": 3.0, "limpo": 2.5, "escuro": 1.5, "roxo": 0.0, "banana": -2.0}


def mostrar(titulo: str, probs: dict[str, float]) -> None:
    print(f"\n{titulo}")
    for token, p in probs.items():
        print(f"  {token:<8} {p:>6.1%} {'#' * round(p * 40)}")


def simular() -> None:
    for t in (0, 0.5, 1.0, 2.0):
        mostrar(f"temperature={t}", softmax(LOGITS, t))
    mostrar("temperature=1.0, top_p=0.9", aplicar_top_p(softmax(LOGITS), 0.9))
    mostrar("temperature=2.0, top_p=0.9", aplicar_top_p(softmax(LOGITS, 2.0), 0.9))


def testar_no_ollama(modelo: str) -> None:
    import ollama

    for t in (0.0, 1.0, 2.0):
        print(f"\ntemperature={t}")
        for _ in range(3):
            r = ollama.generate(model=modelo, prompt="Invente um nome para uma cafeteria. So o nome.",
                                options={"temperature": t, "num_predict": 200})
            print("  -", r.response.strip())


parser = argparse.ArgumentParser()
parser.add_argument("--ollama", metavar="MODELO")
args = parser.parse_args()
if args.ollama:
    testar_no_ollama(args.ollama)
else:
    simular()
