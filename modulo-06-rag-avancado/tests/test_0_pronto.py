"""Ja passa: dados preparados, imagens, entidades e montagem do prompt."""

import json

from falsos import ClienteFalso

from rag.base import RAIZ, ler_documentos, secoes
from rag.buscador import MODULO_5, Config, criar_trechos
from rag.geracao import criticar, fontes_citadas, montar_conteudo
from rag.grafo import carregar_grafo, encontrar_entidades
from rag.preparo import descrever_imagem, extrair_triplas
from rag.tipos import Trecho

DADOS = RAIZ / "dados"


def test_dados_preparados_combinam_com_os_documentos():
    docs = ler_documentos()
    chaves = {f"{d.arquivo}|{s}" for d in docs for s, _ in secoes(d.markdown)}
    assert json.loads((DADOS / "contextos.json").read_text(encoding="utf-8")).keys() <= chaves
    texto = {d.arquivo: d.markdown for d in docs}
    for t in carregar_grafo(DADOS / "grafo.json"):  # nenhuma entidade inventada
        for entidade in (t.origem, t.destino):
            if entidade.startswith("RN-"):  # deduzido da regra "codigos que comecam com RN-52"
                assert entidade[:5] in texto[t.arquivo] and entidade in texto["codigos-de-erro.md"]
            else:
                assert entidade in texto[t.arquivo]
    for imagem in json.loads((DADOS / "imagens.json").read_text(encoding="utf-8")):
        assert (RAIZ / "documentos" / imagem).exists()


def test_contexto_vai_para_a_busca_e_nao_para_o_texto():
    trechos = criar_trechos(ler_documentos(), Config())
    t = next(t for t in trechos if t.arquivo == "contrato-2024-017.md" and "Pagamento" in t.secao)
    assert "Farmácias Vida" in t.texto_busca and "Farmácias Vida" not in t.texto
    assert t.texto in t.pai
    antes = criar_trechos(ler_documentos(), MODULO_5)
    assert all(not t.contexto and not t.imagem for t in antes)


def test_entidades_citadas_na_pergunta():
    grafo = carregar_grafo(DADOS / "grafo.json")
    assert encontrar_entidades(grafo, "Quem cuida do rn-5204?") == {"RN-5204"}
    assert encontrar_entidades(grafo, "o cliente FARMACIAS VIDA ligou") == {"Farmácias Vida"}
    assert encontrar_entidades(grafo, "vida longa") == set()


def test_fonte_com_imagem_manda_a_imagem_junto():
    trechos = [Trecho("a", "a.md"), Trecho("grafico", "g.png", imagem=RAIZ / "documentos" / "grafico-diesel.png")]
    blocos = montar_conteudo("Qual?", trechos, critica="faltou o mes")
    assert [b["type"] for b in blocos] == ["text", "text", "image", "text"]
    assert "Pergunta: Qual?" in blocos[-1]["text"] and "faltou o mes" in blocos[-1]["text"]


def test_chamadas_de_preparo_e_critica():
    cliente = ClienteFalso(
        "um grafico",
        '{"triplas": [{"origem": "Ana", "relacao": "lidera", "destino": "Sul"}]}',
        '{"sustentada": false, "problema": "valor trocado"}',
    )
    assert descrever_imagem(cliente, RAIZ / "documentos" / "fluxo-avaria.png") == "um grafico"
    assert extrair_triplas(cliente, "doc")[0]["destino"] == "Sul"
    assert criticar(cliente, "?", "r", [Trecho("a", "a.md")]).problema == "valor trocado"


def test_fontes_citadas():
    a, b = Trecho("a", "a.md"), Trecho("b", "b.md")
    assert fontes_citadas("Sim [2]. Nao [7].", [a, b]) == {2: b}
