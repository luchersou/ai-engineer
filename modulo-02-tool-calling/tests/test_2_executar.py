import json

from falsos import tool

from agente.execucao import executar


def falha(x):
    raise ValueError("x fora do intervalo")


TOOLS = {
    "texto": tool("texto", lambda x: f"recebi {x}"),
    "dados": tool("dados", lambda x: {"valor": x, "nome": "João"}),
    "falha": tool("falha", falha),
}


def test_texto_passa_direto():
    assert executar(TOOLS, "texto", {"x": 1}) == ("recebi 1", False)


def test_outros_tipos_viram_json_legivel():
    conteudo, erro = executar(TOOLS, "dados", {"x": 1})
    assert json.loads(conteudo) == {"valor": 1, "nome": "João"}
    assert "João" in conteudo  # sem ensure_ascii=False viraria João
    assert erro is False


def test_excecao_vira_texto_para_o_modelo():
    assert executar(TOOLS, "falha", {"x": 1}) == ("ValueError: x fora do intervalo", True)


def test_argumento_errado_tambem_vira_texto():
    conteudo, erro = executar(TOOLS, "texto", {"y": 1})
    assert erro is True and "TypeError" in conteudo


def test_tool_inexistente_lista_as_opcoes():
    conteudo, erro = executar(TOOLS, "voar", {})
    assert erro is True
    assert all(nome in conteudo for nome in TOOLS)
