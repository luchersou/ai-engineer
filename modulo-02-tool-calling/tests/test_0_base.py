"""A base: calculadora, clima e definicoes das tools."""

import pytest

from agente.ferramentas import FERRAMENTAS, calculadora, clima


@pytest.mark.parametrize("expressao, esperado", [
    ("2 + 3 * 4", 14), ("(2 + 3) * 4", 20), ("-5 + 2", -3), ("2 ** 10", 1024), ("7 / 2", 3.5),
])
def test_calculadora(expressao, esperado):
    assert calculadora(expressao) == esperado


@pytest.mark.parametrize("expressao", [
    "__import__('os').getcwd()", "open('x')", "x + 1", "'a' * 3", "9 ** 9 ** 9", "1+" * 200 + "1",
])
def test_calculadora_nao_executa_codigo(expressao):
    with pytest.raises(ValueError):
        calculadora(expressao)


def test_clima():
    assert clima("São Paulo")["condicao"] == "garoa"
    with pytest.raises(ValueError, match="recife"):  # o erro lista as opcoes
        clima("Atlantida")


def test_definicoes_no_formato_da_api():
    for nome, f in FERRAMENTAS.items():
        d = f.definicao()
        assert d["name"] == nome and d["strict"] is True
        assert d["input_schema"]["additionalProperties"] is False
        assert d["input_schema"]["required"] == list(d["input_schema"]["properties"])
