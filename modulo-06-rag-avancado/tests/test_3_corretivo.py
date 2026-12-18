from rag.corretivo import Busca, buscar_corretivo
from rag.tipos import Trecho

BOM, MEDIO, RUIM = Trecho("bom", "x"), Trecho("medio", "x"), Trecho("ruim", "x")


def classificador(respostas):
    chamadas = []

    def classificar(pergunta):
        chamadas.append(pergunta)
        return respostas[pergunta]

    return classificar, chamadas


def test_descarta_os_irrelevantes():
    classificar, chamadas = classificador({"p": [(BOM, 3.0), (MEDIO, -6.0), (RUIM, -9.0)]})
    assert buscar_corretivo(classificar, lambda p: "nao usar", "p", corte=-6.0) == Busca([BOM, MEDIO], "direto")
    assert chamadas == ["p"]


def test_reformula_uma_vez():
    classificar, chamadas = classificador({"p": [(RUIM, -9.0)], "nova": [(BOM, 1.0), (RUIM, -9.0)]})
    assert buscar_corretivo(classificar, lambda p: "nova", "p", corte=-6.0) == Busca([BOM], "reformulado")
    assert chamadas == ["p", "nova"]


def test_desiste_em_vez_de_entregar_lixo():
    classificar, chamadas = classificador({"p": [(RUIM, -9.0)], "nova": []})
    assert buscar_corretivo(classificar, lambda p: "nova", "p") == Busca([], "sem_resposta")
    assert chamadas == ["p", "nova"]


def test_sem_reformulador():
    classificar, chamadas = classificador({"p": [(RUIM, -9.0)]})
    assert buscar_corretivo(classificar, None, "p") == Busca([], "sem_resposta")
    assert chamadas == ["p"]
