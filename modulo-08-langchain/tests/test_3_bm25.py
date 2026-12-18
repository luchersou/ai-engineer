from falsos import doc

from rag_lc.lexica import BuscaBM25

DOCS = [
    doc("O erro RN-5204 indica rota acima do limite.", "1"),
    doc("O auxílio-creche é de R$ 650 por mês.", "2"),
    doc("O vale-refeição é creditado todo mês.", "3"),
    doc("Notebook perdido: avise a segurança.", "4"),
]


def ids(docs):
    return [d.metadata["id"] for d in docs]


def test_acha_codigo_e_deixa_de_fora_quem_nao_tem_nada_em_comum():
    assert ids(BuscaBM25.de_documentos(DOCS).invoke("o que é rn-5204?")) == ["1"]


def test_sem_acento_e_sem_maiuscula():
    assert ids(BuscaBM25.de_documentos(DOCS).invoke("CRECHE?")) == ["2"]


def test_ordem_e_limite():
    resultado = ids(BuscaBM25.de_documentos(DOCS, k=1).invoke("creche notebook notebook"))
    assert len(resultado) == 1


def test_nada_em_comum_devolve_vazio():
    assert BuscaBM25.de_documentos(DOCS).invoke("lasanha") == []


def test_mais_palavras_em_comum_vem_primeiro():
    assert ids(BuscaBM25.de_documentos(DOCS).invoke("erro rota limite creche"))[0] == "1"


def test_sem_documentos():
    assert BuscaBM25.de_documentos([]).invoke("creche") == []
