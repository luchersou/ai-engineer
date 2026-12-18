from agente.ferramentas import FERRAMENTAS, buscar


def titulos(consulta):
    return [d["titulo"] for d in buscar(consulta)]


def test_acha_no_titulo_e_no_texto_sem_diferenciar_maiusculas():
    assert titulos("FERIAS") == ["Ferias"]
    assert titulos("auxilio internet") == ["Trabalho remoto"]


def test_mais_palavras_em_comum_vem_primeiro():
    # "dias" aparece nos tres documentos; "periodos" e "antecedencia", so em Ferias.
    resultado = titulos("dias periodos antecedencia")
    assert resultado[0] == "Ferias"
    assert len(resultado) == 3


def test_nada_encontrado_e_lista_vazia():
    assert buscar("estacionamento") == []


def test_palavras_curtas_nao_contam():
    assert buscar("de por em") == []


def test_descricao_foi_escrita():
    descricao = FERRAMENTAS["buscar"].descricao
    assert "TODO" not in descricao
    assert len(descricao) >= 60, "diga o que ha na base e quando usar"
