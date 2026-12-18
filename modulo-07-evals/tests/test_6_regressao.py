from evals.regressao import verificar_regressao

BASE = {"modulo5": {"recall@4": 0.80, "mrr": 0.70}}


def test_igual_passa():
    assert verificar_regressao(BASE, BASE) == []


def test_melhora_e_coisa_nova_passam():
    atual = {"modulo5": {"recall@4": 0.95, "mrr": 0.70, "ndcg@4": 0.1}, "avancado": {"mrr": 0.1}}
    assert verificar_regressao(atual, BASE) == []


def test_queda_dentro_da_tolerancia_passa():
    assert verificar_regressao({"modulo5": {"recall@4": 0.79, "mrr": 0.70}}, BASE, tolerancia=0.02) == []


def test_queda_alem_da_tolerancia_falha():
    problemas = verificar_regressao({"modulo5": {"recall@4": 0.80, "mrr": 0.60}}, BASE, tolerancia=0.02)
    assert problemas == ["modulo5 mrr: 0.70 -> 0.60"]


def test_o_que_sumiu_falha():
    assert verificar_regressao({}, BASE) == ["modulo5: nao rodou"]
    assert verificar_regressao({"modulo5": {"recall@4": 0.8}}, BASE) == ["modulo5 mrr: sumiu"]
