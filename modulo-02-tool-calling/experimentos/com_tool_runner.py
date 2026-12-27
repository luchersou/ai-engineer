"""O mesmo agente com o tool runner do SDK (beta), para comparar com o loop escrito a mao.

O decorador monta o schema a partir dos tipos e da docstring, e o runner faz o while.
Se uma tool falha, ele imprime o traceback, devolve o erro ao modelo e continua.

Uso: uv run python experimentos/com_tool_runner.py "Quanto e 17% de 2340?"
"""

import json
import sys

import anthropic
from anthropic import beta_tool

from agente import ferramentas
from agente.loop import MAX_TOKENS, MODELO, SYSTEM


@beta_tool
def calculadora(expressao: str) -> str:
    """Calcula uma expressao aritmetica e devolve o numero exato.

    Args:
        expressao: Numeros, parenteses e + - * / % **. Ex.: '(120 * 3) / 2'
    """
    return str(ferramentas.calculadora(expressao))


@beta_tool
def clima(cidade: str) -> str:
    """Devolve a temperatura em Celsius e a condicao do tempo agora em uma cidade brasileira.

    Args:
        cidade: So o nome, ex.: 'Recife'
    """
    return json.dumps(ferramentas.clima(cidade), ensure_ascii=False)


if len(sys.argv) < 2:
    sys.exit(__doc__)

runner = anthropic.Anthropic().beta.messages.tool_runner(
    model=MODELO,
    max_tokens=MAX_TOKENS,
    system=SYSTEM,
    tools=[calculadora, clima],
    messages=[{"role": "user", "content": sys.argv[1]}],
    max_iterations=10,
)
for mensagem in runner:
    for bloco in mensagem.content:
        if bloco.type == "tool_use":
            print(f"  -> {bloco.name}({bloco.input})")
        elif bloco.type == "text":
            print(bloco.text)
