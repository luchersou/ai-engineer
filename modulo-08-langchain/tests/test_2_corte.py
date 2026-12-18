from langchain_core.documents import Document

from rag_lc.corte import cortar_por_estrutura

LONGO = " ".join(f"Frase numero {i} sobre hotel." for i in range(40))  # ~1200 caracteres
MARKDOWN = f"""Introducao sem titulo.

# Manual

Texto do manual.

## Hospedagem

{LONGO}

## Vazia

## Comida

R$ 130 por dia.
"""
ORIGINAL = Document(MARKDOWN, metadata={"arquivo": "m.md", "area": "viagens", "vigente": False})


def cortar():
    return cortar_por_estrutura([ORIGINAL])


def test_secao_vira_caminho_de_titulos():
    secoes = [t.metadata["secao"] for t in cortar()]
    assert secoes[0] == ""
    assert secoes[1] == "Manual"
    assert secoes[-1] == "Manual > Comida"
    assert secoes.count("Manual > Hospedagem") >= 3
    assert "Manual > Vazia" not in secoes  # secao sem corpo nao gera trecho


def test_secao_vai_no_comeco_do_texto_e_o_titulo_nao():
    trechos = cortar()
    assert trechos[0].page_content == "Introducao sem titulo."
    assert trechos[-1].page_content == "Manual > Comida\nR$ 130 por dia."
    assert not any("#" in t.page_content for t in trechos)


def test_secoes_grandes_sao_cortadas():
    for t in cortar():
        texto = t.page_content.removeprefix(t.metadata["secao"] + "\n")
        assert len(texto) <= 400


def test_metadata_do_documento_original_continua():
    for t in cortar():
        assert t.metadata["arquivo"] == "m.md" and t.metadata["area"] == "viagens"
        assert t.metadata["vigente"] is False
        assert not {"h1", "h2", "h3"} & t.metadata.keys()


def test_ids_por_arquivo():
    outro = Document("# A\n\nx", metadata={"arquivo": "n.md", "area": "rh", "vigente": True})
    ids = [t.metadata["id"] for t in cortar_por_estrutura([ORIGINAL, outro])]
    assert ids[0] == "m.md#0" and ids[-1] == "n.md#0"
    assert len(ids) == len(set(ids))


def test_nao_altera_o_documento_recebido():
    cortar()
    assert ORIGINAL.metadata == {"arquivo": "m.md", "area": "viagens", "vigente": False}
