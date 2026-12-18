"""Ja passa: leitores, tokenizador, prompts, cadeias de consulta e o funil sem BM25 e sem rerank."""

from falsos import LlmFalso, doc
from langchain_core.documents import Document
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.messages import AIMessage, HumanMessage

from rag_lc.busca import BASELINE, Config, indexar, montar_buscador
from rag_lc.cadeia import citadas, formatar_fontes
from rag_lc.consulta import cadeia_hyde, cadeia_reescrita, cadeia_variacoes, fundir
from rag_lc.corte import cortar_recursivo
from rag_lc.leitores import MODULO_5, ler_html, ler_pdf
from rag_lc.lexica import tokenizar


def test_leitores_recuperam_titulos():
    assert "## 3. Hospedagem" in ler_pdf(MODULO_5 / "documentos" / "manual-viagens.pdf")
    html = ler_html(MODULO_5 / "documentos" / "beneficios.html")
    assert "## Família" in html and "console.log" not in html


def test_tokenizar():
    assert tokenizar("O auxílio-creche é RN-5204") == ["auxilio-creche", "auxilio", "creche", "rn-5204", "rn", "5204"]


def test_corte_recursivo_leva_metadata_e_numera():
    original = Document("a " * 300, metadata={"arquivo": "x.md", "vigente": False})
    trechos = cortar_recursivo([original, Document("curto", metadata={"arquivo": "y.md"})])
    assert [t.metadata["id"] for t in trechos] == ["x.md#0", "x.md#1", "y.md#0"]
    assert all(len(t.page_content) <= 400 for t in trechos)
    assert trechos[0].metadata["vigente"] is False


def test_fontes_numeradas_e_citacoes():
    a, b = doc("texto a", "1"), doc("texto b", "2", arquivo="b.md")
    assert formatar_fontes([a, b]).startswith('<fonte id="1" origem="a.md">\ntexto a\n</fonte>')
    assert citadas("Sim [2]. Nao [1, 7].", [a, b]) == {2: b, 1: a}


def test_fundir_por_id():
    a, b, c = doc("a", "a"), doc("b", "b"), doc("c", "c")
    assert fundir([[a, b], [c, b], [b]]) == [b, a, c]


def test_funil_filtra_antes_de_escolher():
    trechos = [doc("hotel antigo", "1", vigente=False), doc("hotel novo", "2"), doc("hotel ti", "3", area="ti")]
    loja = indexar(trechos, DeterministicFakeEmbedding(size=16))
    config = Config(hibrida=False, rerank=False)
    assert {d.metadata["id"] for d in montar_buscador(trechos, loja, config, k=3).invoke("hotel")} == {"2", "3"}
    assert [d.metadata["id"] for d in montar_buscador(trechos, loja, config, k=3, area="ti").invoke("x")] == ["3"]
    assert len(montar_buscador(trechos, loja, BASELINE, k=3).invoke("hotel")) == 3


def test_reescrita_recebe_o_historico_como_mensagens():
    llm = LlmFalso("Qual o limite de hotel em Recife?")
    historico = [HumanMessage("limite de hotel em SP?"), AIMessage("R$ 480 [1]")]
    assert cadeia_reescrita(llm).invoke({"historico": historico, "pergunta": "e em Recife?"}) == (
        "Qual o limite de hotel em Recife?"
    )
    tipos = [m.type for m in llm.recebidos[0]]
    assert tipos == ["system", "human", "ai", "human"]


def test_variacoes_estruturadas_e_hyde():
    llm = LlmFalso("  Paragrafo inventado.  ")
    assert cadeia_variacoes(llm).invoke("hotel?") == ["v1", "v2", "v3"]
    assert llm.metodo == "json_schema"
    assert cadeia_hyde(llm).invoke("hotel?") == ["Paragrafo inventado."]
