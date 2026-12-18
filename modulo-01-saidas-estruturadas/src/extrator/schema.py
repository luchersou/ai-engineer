"""O contrato: que dados queremos, em que formato.

Ha dois tipos de regra, e a diferenca e o centro deste modulo:
  - FORMA: "salario_min e numero ou null". Cabe no JSON Schema, e a API consegue garantir.
  - SENTIDO: "salario_min nao pode ser maior que salario_max". Nao cabe no JSON Schema;
    so o seu codigo pega.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Vaga(BaseModel):
    # Campo inventado pelo modelo vira erro, em vez de ser ignorado em silencio.
    model_config = ConfigDict(extra="forbid")

    # As descricoes vao no schema enviado ao modelo: elas tambem sao prompt.
    titulo: str = Field(description="Cargo, sem a senioridade. Ex.: 'Desenvolvedor Backend'")
    empresa: str | None = Field(description="Nome da empresa, ou null se nao for citado")
    # "nao_informado" da ao modelo uma saida honesta. Sem ela, ele e obrigado a chutar.
    senioridade: Literal["junior", "pleno", "senior", "nao_informado"]
    modalidade: Literal["remoto", "hibrido", "presencial", "nao_informado"]
    salario_min: float | None = Field(description="Salario mensal minimo. '8k' = 8000. Null se nao citado")
    salario_max: float | None = Field(description="Salario mensal maximo. Null se nao citado")
    tecnologias: list[str] = Field(description="Tecnologias citadas, com a grafia oficial")

    @model_validator(mode="after")
    def validar_faixa_salarial(self) -> "Vaga":
        """TODO 1: levante ValueError se salario_min for maior que salario_max.

        - So compare quando os dois existirem (qualquer um pode ser None).
        - Escreva uma mensagem clara, com os dois valores: no TODO 4 quem vai ler
          essa mensagem e o proprio modelo, para se corrigir.
        """
        return self
