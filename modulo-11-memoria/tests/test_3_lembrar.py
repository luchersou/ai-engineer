"""TODO 3: lembrar sem duplicar."""

from falsos import EmbedderFalso

from chatbot.longo import Memoria

VETORES = {
    "Trabalha em Curitiba": [1, 0, 0],
    "Trabalha na filial de Curitiba": [1, 0.1, 0],  # quase a mesma coisa
    "Mudou para a filial de Joinville": [0.95, 0.25, 0],  # a mesma "gaveta": a filial dela
    "Prefere respostas em topicos": [0, 1, 0],
    "Toma cafe sem acucar": [0, 0.3, 1],
}


def memoria(tmp_path):
    return Memoria(tmp_path / "m.sqlite", EmbedderFalso(VETORES))


def test_lembrancas_diferentes_sao_novas(tmp_path):
    m = memoria(tmp_path)
    assert m.lembrar("ana", "Trabalha em Curitiba") == "nova"
    assert m.lembrar("ana", "Prefere respostas em topicos") == "nova"
    assert m.lembrancas("ana") == ["Trabalha em Curitiba", "Prefere respostas em topicos"]


def test_quase_igual_atualiza_em_vez_de_duplicar(tmp_path):
    m = memoria(tmp_path)
    m.lembrar("ana", "Trabalha em Curitiba")
    m.lembrar("ana", "Prefere respostas em topicos")
    assert m.lembrar("ana", "Trabalha na filial de Curitiba") == "atualizada"
    assert m.lembrar("ana", "Mudou para a filial de Joinville") == "atualizada"
    # A versao mais nova fica no lugar da antiga (mesma posicao).
    assert m.lembrancas("ana") == ["Mudou para a filial de Joinville", "Prefere respostas em topicos"]


def test_compara_so_com_as_do_mesmo_usuario(tmp_path):
    m = memoria(tmp_path)
    m.lembrar("ana", "Trabalha em Curitiba")
    assert m.lembrar("bia", "Trabalha na filial de Curitiba") == "nova"
    assert m.lembrancas("ana") == ["Trabalha em Curitiba"]
    assert m.lembrancas("bia") == ["Trabalha na filial de Curitiba"]


def test_sobrevive_a_reabrir_o_arquivo(tmp_path):
    memoria(tmp_path).lembrar("ana", "Trabalha em Curitiba")
    assert memoria(tmp_path).lembrar("ana", "Trabalha na filial de Curitiba") == "atualizada"
