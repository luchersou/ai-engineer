from falsos import LlmFalso, buscador_falso, doc

from rag_lc.cadeia import NAO_SEI, montar_cadeia

A, B = doc("Diaria em SP: R$ 480.", "1", arquivo="viagens.pdf"), doc("Outra coisa.", "2")


def test_busca_gera_e_devolve_as_fontes_junto():
    buscador, buscas = buscador_falso({"hotel?": [A, B]})
    llm = LlmFalso("R$ 480 [1].")
    r = montar_cadeia(buscador, llm).invoke({"pergunta": "hotel?"})
    assert r == {"pergunta": "hotel?", "fontes": [A, B], "resposta": "R$ 480 [1]."}
    assert buscas == ["hotel?"]


def test_prompt_tem_system_fontes_e_pergunta():
    buscador, _ = buscador_falso({"hotel?": [A]})
    llm = LlmFalso("ok")
    montar_cadeia(buscador, llm).invoke({"pergunta": "hotel?"})
    system, humano = llm.recebidos[0]
    assert system.type == "system" and NAO_SEI in system.content
    assert '<fonte id="1" origem="viagens.pdf">\nDiaria em SP: R$ 480.\n</fonte>' in humano.content
    assert humano.content.endswith("Pergunta: hotel?")


def test_sem_fontes_nao_chama_o_modelo():
    buscador, _ = buscador_falso({})
    llm = LlmFalso()  # sem respostas: se for chamado, quebra
    r = montar_cadeia(buscador, llm).invoke({"pergunta": "lasanha?"})
    assert r["resposta"] == NAO_SEI and r["fontes"] == []
    assert llm.recebidos == []
