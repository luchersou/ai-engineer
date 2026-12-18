from rag.chunking import chunk_por_estrutura
from rag.leitores import ler_documentos


def test_secao_e_o_caminho_de_titulos():
    md = "# Manual\n\nIntro.\n\n## Hotel\n\nAte 340.\n\n### Exterior\n\nCaso a caso.\n\n## Comida\n\nAte 130."
    assert chunk_por_estrutura(md) == [
        ("Manual", "Intro."),
        ("Manual > Hotel", "Ate 340."),
        ("Manual > Hotel > Exterior", "Caso a caso."),
        ("Manual > Comida", "Ate 130."),  # Comida fecha Hotel e Exterior
    ]


def test_titulo_sem_corpo_nao_vira_chunk():
    assert chunk_por_estrutura("# A\n\n## B\n\ntexto") == [("A > B", "texto")]


def test_texto_sem_titulo():
    assert chunk_por_estrutura("so texto") == [("", "so texto")]


def test_cerquilha_sem_espaco_nao_e_titulo():
    assert chunk_por_estrutura("# A\n\n#plantao avisa") == [("A", "#plantao avisa")]


def test_secao_grande_e_dividida_e_repete_o_caminho():
    chunks = chunk_por_estrutura("# A\n\n" + "Uma frase curta. " * 10, tamanho=60)
    assert len(chunks) > 1
    assert all(s == "A" and 0 < len(t) <= 60 and t == t.strip() for s, t in chunks)


def test_documentos_de_verdade():
    secoes = {s for d in ler_documentos() for s, _ in chunk_por_estrutura(d.markdown)}
    assert "Manual de Viagens Corporativas > 3. Hospedagem" in secoes
    assert "Benefícios > Família" in secoes
