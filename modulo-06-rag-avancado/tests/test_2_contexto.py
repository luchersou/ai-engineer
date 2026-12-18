from falsos import ClienteFalso

from rag.preparo import gerar_contexto, montar_pedido_de_contexto


def test_documento_primeiro_e_com_cache():
    (mensagem,) = montar_pedido_de_contexto("DOC", "PEDACO")
    assert mensagem["role"] == "user"
    documento, trecho = mensagem["content"]
    assert documento == {
        "type": "text", "text": "<documento>\nDOC\n</documento>", "cache_control": {"type": "ephemeral"},
    }
    assert trecho == {"type": "text", "text": "<trecho>\nPEDACO\n</trecho>"}


def test_o_comeco_e_identico_entre_trechos():
    """Se algo do trecho vazar para o primeiro bloco, o cache nunca e aproveitado."""
    a, b = (montar_pedido_de_contexto("DOC", t)[0]["content"][0] for t in ("um", "dois"))
    assert a == b


def test_gerar_contexto():
    assert gerar_contexto(ClienteFalso(" Do contrato com a Acme. \n"), "DOC", "PEDACO") == "Do contrato com a Acme."
