"""Como o texto vira tokens. Nao precisa de chave (baixa o vocabulario na primeira vez).

Usa o tiktoken, um tokenizador da OpenAI. Cada fornecedor tem o seu, entao os numeros
NAO valem para Claude ou Gemini. Para contar tokens do Claude use a propria API:
    cliente.messages.count_tokens(model=..., messages=...).input_tokens

Uso: uv run python experimentos/1_tokens.py ["seu texto"]
"""

import sys

import tiktoken

EXEMPLOS = [
    "The cat sat on the mat.",
    "O gato sentou no tapete.",
    "inconstitucionalissimamente",
    "def soma(a, b): return a + b",
    "1234567890",
    "strawberry",
]

sys.stdout.reconfigure(errors="replace")
codificador = tiktoken.get_encoding("o200k_base")

for texto in sys.argv[1:] or EXEMPLOS:
    ids = codificador.encode(texto)
    # Um token pode ser so um pedaco de um caractere acentuado; por isso errors="replace".
    pedacos = [codificador.decode_single_token_bytes(i).decode("utf-8", errors="replace") for i in ids]
    print(f"{len(ids):>3} tokens | {len(texto):>3} caracteres | {pedacos}")
