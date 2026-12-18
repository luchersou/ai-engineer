import pytest
from falsos import VAGA
from pydantic import ValidationError

from extrator.schema import Vaga


def test_faixa_invertida_e_rejeitada_com_mensagem_util():
    with pytest.raises(ValidationError) as erro:
        Vaga(**{**VAGA, "salario_min": 18000, "salario_max": 15000})
    assert "18000" in str(erro.value.errors()[0]["msg"])
    assert "15000" in str(erro.value.errors()[0]["msg"])


@pytest.mark.parametrize("minimo, maximo", [(8000, 10000), (8000, 8000), (None, 9000), (9000, None), (None, None)])
def test_faixas_validas(minimo, maximo):
    Vaga(**{**VAGA, "salario_min": minimo, "salario_max": maximo})
