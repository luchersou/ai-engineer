"""Golden, evidencias, amostra, juiz e medicao de custo."""

import json

import pytest
from falsos import ClienteFalso

from evals.golden import GOLDEN, INFORMAL, Caso, amostrar, carregar_golden
from evals.juiz import julgar_correcao, julgar_utilidade, verificar_afirmacoes
from evals.llm import ClienteMedido
from evals.metricas import concordancia, evidencias_achadas, kappa_de_cohen
from rag.base import RAIZ as RAIZ_RAG
from rag.base import ler_documentos
from rag.tipos import Trecho


def _limpar(t):
    return " ".join(t.split())


def test_golden_coerente_com_os_documentos():
    casos = carregar_golden(GOLDEN)
    assert len(casos) == 39
    casos += carregar_golden(INFORMAL)
    textos = {d.arquivo: _limpar(d.markdown) for d in ler_documentos()}
    imagens = json.loads((RAIZ_RAG / "dados" / "imagens.json").read_text(encoding="utf-8"))
    textos |= {nome: _limpar(descricao) for nome, descricao in imagens.items()}
    for c in casos:
        onde = [textos[c.arquivo]] if c.arquivo else list(textos.values())
        for e in c.evidencias:  # evidencia que nao existe faria o caso falhar para sempre
            assert any(e in t for t in onde), f"{c.id}: '{e}' nao esta nos documentos"


def test_evidencias_por_trecho():
    caso = Caso("x", "ligacao", "?", "r", ("Atlas", "Helena"))
    trechos = [Trecho("nada", "a.md"), Trecho("equipe  Atlas", "a.md"), Trecho("Atlas e Helena", "b.md")]
    assert evidencias_achadas(caso, trechos) == [set(), {"Atlas"}, {"Atlas", "Helena"}]


def test_evidencia_de_outro_arquivo_nao_vale():
    caso = Caso("x", "contrato", "?", "r", ("15 dias",), arquivo="certo.md")
    assert evidencias_achadas(caso, [Trecho("15 dias", "outro.md"), Trecho("15 dias", "certo.md")]) == [
        set(),
        {"15 dias"},
    ]


def test_tabela_precisa_do_cabecalho_junto():
    caso = Caso("x", "tabela", "?", "r", ("Custo", "Recife | 9"), juntos=True)
    trechos = [Trecho("| Recife | 9 |", "t.md"), Trecho("| Custo |\n| Recife | 9 |", "t.md")]
    assert evidencias_achadas(caso, trechos) == [set(), {"Custo", "Recife | 9"}]


def test_amostra_estratificada():
    casos = carregar_golden()
    amostra = amostrar(casos, 1)
    assert len(amostra) == len({c.tipo for c in casos})
    assert amostrar(casos, 0) == casos


def test_concordancia():
    assert concordancia([True, False, False, True], [True, True, False, False]) == {
        "acuracia": 0.5,
        "kappa": 0.0,
        "aprovou_errada": 1,
        "reprovou_certa": 1,
    }


def test_kappa_desmascara_o_juiz_que_aprova_tudo():
    humano = [True] * 9 + [False]
    assert concordancia(humano, [True] * 10)["acuracia"] == 0.9  # parece otimo
    assert kappa_de_cohen(humano, [True] * 10) == pytest.approx(0)  # mas e igual a chutar
    assert kappa_de_cohen(humano, humano) == pytest.approx(1)
    assert kappa_de_cohen([True, False], [False, True]) == pytest.approx(-1)
    assert kappa_de_cohen([True, True], [True, True]) is None  # sem variacao, nao ha o que medir


def test_juiz_de_correcao_pensa_antes_de_decidir():
    cliente = ClienteFalso({"motivo": "valor trocado", "correta": False})
    v = julgar_correcao(cliente, "Quanto?", "R$ 480", "R$ 340")
    assert (v.correta, v.motivo) == (False, "valor trocado")
    schema = cliente.pedidos[0]["output_config"]["format"]["schema"]
    assert list(schema["properties"]) == ["motivo", "correta"]
    assert "<resposta>R$ 340</resposta>" in cliente.pedidos[0]["messages"][0]["content"]


def test_vereditos_por_item():
    cliente = ClienteFalso(
        {"vereditos": [{"motivo": "", "apoiada": True}, {"motivo": "", "apoiada": False}]},
        {"vereditos": [{"motivo": "", "util": True}]},
    )
    assert verificar_afirmacoes(cliente, ["a", "b"], ["fonte"]) == [True, False]
    with pytest.raises(ValueError):  # 2 fontes, 1 veredito: o juiz se perdeu
        julgar_utilidade(cliente, "?", "r", ["f1", "f2"])
    assert julgar_utilidade(cliente, "?", "r", []) == []  # sem fonte, sem chamada


def test_cliente_medido_soma_tokens():
    medido = ClienteMedido(ClienteFalso({"a": 1}, {"b": 2}))
    medido.messages.create(model="m")
    medido.messages.create(model="m")
    assert medido.medida() | {"segundos": 0} == {
        "chamadas": 2,
        "tokens_entrada": 20,
        "tokens_saida": 4,
        "segundos": 0,
    }
