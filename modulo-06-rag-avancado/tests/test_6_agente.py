from falsos import ClienteFalso, pede, texto

from rag.agente import rodar_agente
from rag.tipos import Trecho

A, B = Trecho("texto A", "a.md"), Trecho("texto B", "b.md")
BASE = {"um": [A], "dois": [A, B], "nada": []}
TOOLS = {"buscar_documentos": BASE.__getitem__, "consultar_grafo": lambda c: [B]}


def resultados(pedido):
    """Junta o texto de cada tool_result da ultima mensagem."""
    return ["".join(b["text"] for b in r["content"]) if isinstance(r["content"], list) else r["content"]
            for r in pedido["messages"][-1]["content"]]


def test_responde_sem_buscar():
    r = rodar_agente(ClienteFalso("oi!"), TOOLS, "oi")
    assert (r.texto, r.trechos, r.buscas) == ("oi!", [], [])


def test_numeracao_continua_entre_buscas():
    cliente = ClienteFalso(
        [texto("Vou buscar."), pede("1", "buscar_documentos", "um")],
        [pede("2", "buscar_documentos", "dois")],
        "Final [2].",
    )
    r = rodar_agente(cliente, TOOLS, "?")
    assert r.texto == "Final [2]."
    assert r.trechos == [A, B]  # A apareceu nas duas buscas, mas e uma fonte so
    assert r.buscas == [("buscar_documentos", "um"), ("buscar_documentos", "dois")]
    segunda = resultados(cliente.pedidos[2])[0]
    assert '<fonte id="1" origem="a.md">' in segunda and '<fonte id="2" origem="b.md">' in segunda
    assert [m["role"] for m in cliente.pedidos[2]["messages"]] == ["user", "assistant", "user", "assistant", "user"]
    assert len(cliente.pedidos[1]["messages"][1]["content"]) == 2  # content inteiro, nao so o tool_use


def test_buscas_paralelas_em_uma_mensagem():
    cliente = ClienteFalso(
        [pede("1", "buscar_documentos", "um"), pede("2", "consultar_grafo", "x")], "ok"
    )
    rodar_agente(cliente, TOOLS, "?")
    blocos = cliente.pedidos[1]["messages"][-1]["content"]
    assert [b["tool_use_id"] for b in blocos] == ["1", "2"]


def test_erros_voltam_para_o_modelo():
    cliente = ClienteFalso(
        [pede("1", "voar", "x"), pede("2", "buscar_documentos", "quebra"), pede("3", "buscar_documentos", "nada")], "ok"
    )
    rodar_agente(cliente, TOOLS, "?")
    inexistente, quebrada, vazia = cliente.pedidos[1]["messages"][-1]["content"]
    assert inexistente["is_error"] is True and quebrada["is_error"] is True
    assert not vazia.get("is_error")  # nao achar nada e um resultado valido


def test_ultimo_passo_obriga_a_responder():
    cliente = ClienteFalso(*[[pede(str(i), "buscar_documentos", "um")] for i in range(2)], "com o que tenho [1]")
    r = rodar_agente(cliente, TOOLS, "?", max_passos=3)
    assert r.texto == "com o que tenho [1]"
    assert [p.get("tool_choice") for p in cliente.pedidos] == [None, None, {"type": "none"}]
