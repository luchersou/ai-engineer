from falsos import doc

from rag_lc.modelos import Reordenador

NOTAS = {"ruim": -5.0, "bom": 3.0, "medio": 0.5}


def pontuador():
    chamadas = []

    def pontuar(pergunta, textos):
        chamadas.append((pergunta, textos))
        return [NOTAS[t] for t in textos]

    return pontuar, chamadas


def test_ordena_e_corta():
    pontuar, chamadas = pontuador()
    docs = [doc("ruim", "1"), doc("bom", "2"), doc("medio", "3")]
    saida = Reordenador(pontuar=pontuar, top_n=2).compress_documents(docs, "pergunta")
    assert [d.page_content for d in saida] == ["bom", "medio"]
    assert [d.metadata["nota_rerank"] for d in saida] == [3.0, 0.5]
    assert chamadas == [("pergunta", ["ruim", "bom", "medio"])]


def test_nao_mexe_nos_documentos_recebidos():
    pontuar, _ = pontuador()
    docs = [doc("bom", "1")]
    Reordenador(pontuar=pontuar).compress_documents(docs, "p")
    assert "nota_rerank" not in docs[0].metadata


def test_lista_vazia_nao_chama_o_modelo():
    pontuar, chamadas = pontuador()
    assert list(Reordenador(pontuar=pontuar).compress_documents([], "p")) == []
    assert chamadas == []
