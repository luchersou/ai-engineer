from falsos import buscador_falso, doc
from langchain_core.runnables import Runnable, RunnableLambda

from rag_lc.consulta import montar_multi_query

A, B, C = doc("a", "a"), doc("b", "b"), doc("c", "c")


def test_original_primeiro_sem_repetir():
    buscador, buscas = buscador_falso({})
    gerar = RunnableLambda(lambda p: ["outra", p, "outra"])
    montar_multi_query(buscador, gerar).invoke("pergunta")
    assert sorted(buscas) == ["outra", "pergunta"]  # batch: a ordem das chamadas pode variar


def test_junta_as_listas_com_rrf():
    buscador, _ = buscador_falso({"p": [A, B], "v1": [B, C], "v2": [B]})
    multi = montar_multi_query(buscador, RunnableLambda(lambda p: ["v1", "v2"]))
    assert [d.metadata["id"] for d in multi.invoke("p")] == ["b", "a", "c"]


def test_corta_em_k_e_encaixa_com_pipe():
    buscador, _ = buscador_falso({"p": [A, B, C]})
    multi = montar_multi_query(buscador, RunnableLambda(lambda p: []), k=2)
    assert isinstance(multi, Runnable)
    assert (multi | (lambda ds: [d.page_content for d in ds])).invoke("p") == ["a", "b"]
