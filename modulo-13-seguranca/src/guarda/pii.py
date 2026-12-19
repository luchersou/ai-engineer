"""Dados pessoais (PII): achar e mascarar. TODO 2.

Regex sozinha erra para os dois lados. "Pedido 12345678901" tem 11 digitos e nao e CPF; e um CPF
pode vir com ou sem pontuacao. O CPF tem digitos verificadores: conferir as contas corta quase
todos os falsos positivos. (Ferramentas como o Presidio, da Microsoft, fazem isto para dezenas de
tipos e linguas; aqui e a versao de bolso para os dados brasileiros do exemplo.)
"""

import re

CPF = re.compile(r"(?<!\d)(\d{3})\.?(\d{3})\.?(\d{3})-?(\d{2})(?!\d)")
CNPJ = re.compile(r"(?<!\d)\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}(?!\d)")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
TELEFONE = re.compile(r"(?<!\d)\(?\d{2}\)?\s?9?\d{4}-?\d{4}(?!\d)")


def cpf_valido(cpf: str) -> bool:
    """TODO 2 (parte 1): True se os 11 digitos de `cpf` (com ou sem pontuacao) fecham as contas.

      - Fique so com os digitos. Tem que haver 11, e nao todos iguais (111.111.111-11 fecha as
        contas, mas nao e valido).
      - 1o verificador: some os 9 primeiros digitos multiplicados por 10, 9, ..., 2.
        resto = soma * 10 % 11; se der 10, vira 0. Tem que ser igual ao 10o digito.
      - 2o verificador: o mesmo com os 10 primeiros, pesos 11, 10, ..., 2, contra o 11o digito.

    Exemplo valido: 529.982.247-25.
    """
    raise NotImplementedError("TODO 2: digitos verificadores do CPF")


def redigir(texto: str) -> str:
    """TODO 2 (parte 2): troca os dados pessoais por marcadores.

      CPF valido -> [CPF]    (CPF invalido fica como esta: e outro numero qualquer)
      CNPJ       -> [CNPJ]
      e-mail     -> [E-MAIL]
      telefone   -> [TELEFONE]

    A ordem importa: CPF e CNPJ antes do telefone, senao "714602380-01" vira telefone pela metade.
    Para o CPF, use CPF.sub com uma funcao que decide pelo cpf_valido.
    """
    raise NotImplementedError("TODO 2: mascarar dados pessoais")
