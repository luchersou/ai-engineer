"""Abordagem 2: structured output. A API restringe a geracao ao schema.

Nao e um prompt mais forte: a cada token, as opcoes que quebrariam o schema sao
descartadas antes do sorteio (o mesmo sorteio do modulo 0).
"""

from anthropic import transform_schema  # noqa: F401

from .llm import Geracao, chamar  # noqa: F401
from .prompts import SYSTEM  # noqa: F401
from .schema import Vaga  # noqa: F401


def gerar(cliente, mensagens: list[dict]) -> Geracao:
    """TODO 3: implemente. Compare com ingenuo.gerar: muda pouca coisa.

    - Passe a `chamar` o argumento:
          formato={"type": "json_schema", "schema": transform_schema(Vaga)}
      transform_schema converte o modelo Pydantic para o subconjunto de JSON Schema
      que a API aceita.
    - Use o SYSTEM puro. INSTRUCAO_JSON agora seria redundante e gastaria tokens.

    Por que nao cliente.messages.parse(output_format=Vaga), que ja devolve a Vaga pronta?
    Porque ele valida dentro do SDK. Aqui queremos o texto original em maos quando a
    validacao falhar, para mostrar o erro ao modelo no TODO 4.
    """
    raise NotImplementedError("TODO 3: estruturado.gerar")
