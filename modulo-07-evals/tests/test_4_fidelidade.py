import pytest
from falsos import ClienteFalso, EmbedderFalso

from evals.executar import julgar_registro
from evals.golden import Caso
from evals.juiz import Fidelidade, fidelidade

RECUSA = "Não encontrei essa informação nos documentos."


def nao_chame(*_):
    raise AssertionError("nao devia chamar o juiz")


def test_conta_apoiadas_e_guarda_as_outras():
    f = fidelidade("x", lambda r: ["a", "b", "c", "d"], lambda afs: [True, False, True, False], RECUSA)
    assert f == Fidelidade(0.5, ["b", "d"])


def test_tudo_apoiado():
    assert fidelidade("x", lambda r: ["a"], lambda afs: [True], RECUSA) == Fidelidade(1.0, [])


def test_recusa_nao_se_aplica():
    assert fidelidade(f"Desculpe. {RECUSA}", nao_chame, nao_chame, RECUSA).nota is None


def test_sem_afirmacoes_nao_se_aplica():
    assert fidelidade("Ok.", lambda r: [], nao_chame, RECUSA).nota is None


def test_juiz_desalinhado_e_erro_nao_nota():
    with pytest.raises(ValueError):
        fidelidade("x", lambda r: ["a", "b"], lambda afs: [True], RECUSA)


# --- O julgamento inteiro de uma resposta, com o juiz falso -------------------------------------

CASO = Caso("c1", "simples", "Diaria em SP?", "R$ 480 por noite.", ("R$ 480",))
REGISTRO = {
    "id": "c1",
    "resposta": "R$ 480 por noite [1], com cafe [2].",
    "fontes": [{"referencia": "a", "texto": "SP: R$ 480 por noite"}, {"referencia": "b", "texto": "outra coisa"}],
    "chamadas": 1, "tokens_entrada": 100, "tokens_saida": 10, "segundos": 1.5,
}


def test_julgamento_completo():
    juiz = ClienteFalso(
        {"motivo": "bate", "correta": True},
        {"afirmacoes": ["diaria e R$ 480", "inclui cafe"]},
        {"vereditos": [{"motivo": "", "apoiada": True}, {"motivo": "", "apoiada": False}]},
        {"perguntas": ["Qual a diaria?", "Quanto custa o hotel?", "Tem cafe?"]},
        {"vereditos": [{"motivo": "", "util": True}, {"motivo": "", "util": False}]},
    )
    linha = julgar_registro(juiz, EmbedderFalso(), CASO, REGISTRO)
    assert linha["correta"] == 1.0
    assert linha["fidelidade"] == 0.5 and linha["sem_apoio"] == ["inclui cafe"]
    assert linha["relevancia"] == pytest.approx(1.0)
    assert linha["chamadas"] == 1  # custo da GERACAO; o do juiz e contado a parte
    assert len(juiz.pedidos) == 5


def test_recusa_indevida_nao_gasta_o_juiz_com_a_resposta():
    juiz = ClienteFalso({"vereditos": [{"motivo": "", "util": True}, {"motivo": "", "util": False}]})
    linha = julgar_registro(juiz, EmbedderFalso(), CASO, {**REGISTRO, "resposta": RECUSA})
    assert linha["correta"] == 0.0 and linha.get("fidelidade") is None
    assert linha["precisao_ctx_juiz"] == 1.0  # a busca ainda e julgada
