"""Dados pessoais (PII): achar e mascarar.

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
    """True se os 11 digitos de `cpf` (com ou sem pontuacao) fecham as contas."""
    digitos = [int(c) for c in cpf if c.isdigit()]
    # Todos iguais (111.111.111-11) fecham as contas, mas nao sao CPF.
    if len(digitos) != 11 or len(set(digitos)) == 1:
        return False
    for n in (9, 10):  # o 1o verificador usa os 9 primeiros digitos; o 2o, os 10 primeiros
        soma = sum(d * peso for d, peso in zip(digitos, range(n + 1, 1, -1)))
        if soma * 10 % 11 % 10 != digitos[n]:  # resto 10 vira 0
            return False
    return True


def redigir(texto: str) -> str:
    """Troca os dados pessoais por marcadores. CPF invalido fica: e outro numero qualquer."""
    # A ordem importa: CPF e CNPJ antes do telefone, senao "714602380-01" vira telefone pela metade.
    texto = CNPJ.sub("[CNPJ]", texto)
    texto = CPF.sub(lambda m: "[CPF]" if cpf_valido(m.group()) else m.group(), texto)
    texto = EMAIL.sub("[E-MAIL]", texto)
    return TELEFONE.sub("[TELEFONE]", texto)
