from falsos import ClienteFalso, vaga_json

from extrator import estruturado
from extrator.extrair import extrair
from extrator.prompts import SYSTEM


def test_envia_o_schema_por_fora_do_prompt():
    cliente = ClienteFalso(vaga_json())
    assert extrair(cliente, "anuncio", estruturado.gerar).vaga.empresa == "Acme"

    pedido = cliente.pedidos[0]
    formato = pedido["output_config"]["format"]
    assert formato["type"] == "json_schema"
    assert "salario_min" in formato["schema"]["properties"]
    assert formato["schema"]["additionalProperties"] is False
    assert pedido["system"] == SYSTEM
