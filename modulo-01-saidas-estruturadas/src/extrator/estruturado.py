"""Abordagem 2: structured output. A API restringe a geracao ao schema.

Nao e um prompt mais forte: a cada token, as opcoes que quebrariam o schema sao
descartadas antes do sorteio (o mesmo sorteio do modulo 0).
"""

from anthropic import transform_schema

from .llm import Geracao, chamar
from .prompts import SYSTEM
from .schema import Vaga


def gerar(cliente, mensagens: list[dict]) -> Geracao:
    """Igual a ingenuo.gerar, menos a INSTRUCAO_JSON: o schema vai por fora do prompt.

    Por que nao cliente.messages.parse(output_format=Vaga), que ja devolve a Vaga pronta?
    Porque ele valida dentro do SDK. Aqui queremos o texto original em maos quando a
    validacao falhar, para mostrar o erro ao modelo no retry (extrair.py).
    """
    # transform_schema converte o Pydantic para o subconjunto de JSON Schema que a API aceita.
    formato = {"type": "json_schema", "schema": transform_schema(Vaga)}
    return chamar(cliente, system=SYSTEM, mensagens=mensagens, formato=formato)
