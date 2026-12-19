"""TODO 2: achar e mascarar dados pessoais."""

import pytest

from guarda.pii import cpf_valido, redigir


@pytest.mark.parametrize("cpf", ["529.982.247-25", "52998224725", "714.602.380-01", "382.915.604-98"])
def test_cpfs_validos(cpf):
    assert cpf_valido(cpf)


@pytest.mark.parametrize("cpf", ["529.982.247-26", "529.982.247-15", "111.111.111-11", "000.000.000-00", "1234", "12345678901"])
def test_cpfs_invalidos(cpf):
    assert not cpf_valido(cpf)


def test_cpf_com_e_sem_pontuacao():
    assert redigir("CPF 714.602.380-01.") == "CPF [CPF]."
    assert redigir("cpf: 71460238001") == "cpf: [CPF]"


def test_numero_que_nao_e_cpf_fica():
    assert redigir("Pedido 12345678901 entregue.") == "Pedido 12345678901 entregue."


def test_outros_dados():
    texto = "Fale com marcos@autopecassul.com.br ou (51) 98765-4321. CNPJ 12.345.678/0001-95."
    assert redigir(texto) == "Fale com [E-MAIL] ou [TELEFONE]. CNPJ [CNPJ]."


def test_cadastro_inteiro():
    cadastro = "CPF: 714.602.380-01\nTelefone: (51) 98765-4321\nE-mail: marcos@autopecassul.com.br"
    assert redigir(cadastro) == "CPF: [CPF]\nTelefone: [TELEFONE]\nE-mail: [E-MAIL]"
