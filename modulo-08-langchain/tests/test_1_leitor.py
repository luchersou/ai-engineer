import inspect
import json

from rag_lc.leitores import LeitorDocumentos


def test_le_os_documentos_do_modulo_5():
    docs = LeitorDocumentos().load()
    assert len(docs) == 8
    nomes = [d.metadata["arquivo"] for d in docs]
    assert nomes == sorted(nomes)
    por_nome = {d.metadata["arquivo"]: d for d in docs}
    assert por_nome["manual-viagens-2023.md"].metadata == {
        "arquivo": "manual-viagens-2023.md",
        "area": "viagens",
        "vigente": False,
    }
    assert "## 3. Hospedagem" in por_nome["manual-viagens.pdf"].page_content


def test_e_um_gerador():
    assert inspect.isgenerator(LeitorDocumentos().lazy_load())


def test_outra_raiz_e_extensao_desconhecida(tmp_path):
    (tmp_path / "dados").mkdir()
    (tmp_path / "documentos").mkdir()
    (tmp_path / "dados" / "metadados.json").write_text(json.dumps({"a.md": {"area": "ti", "vigente": True}}))
    (tmp_path / "documentos" / "a.md").write_text("# Oi", encoding="utf-8")
    (tmp_path / "documentos" / "notas.txt").write_text("ignorar")
    docs = LeitorDocumentos(tmp_path).load()
    assert [(d.page_content, d.metadata["arquivo"]) for d in docs] == [("# Oi", "a.md")]
