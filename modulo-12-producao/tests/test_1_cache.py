"""TODO 1: o cache semantico."""

from falsos import EmbedderFalso, Relogio

from producao.cache_semantico import CacheSemantico

VETORES = {
    "qual o ramal do suporte?": [1, 0, 0],
    "qual e o ramal do suporte de TI?": [0.99, 0.1, 0],  # a mesma pergunta, outras palavras
    "qual o ramal do plantao da Atlas?": [0.8, 0.6, 0],  # parecida, mas OUTRA pergunta
    "como peco um monitor?": [0, 0, 1],
}


def cache(**kw):
    relogio = Relogio()
    return CacheSemantico(EmbedderFalso(VETORES), relogio=relogio, **kw), relogio


def test_vazio_nao_acha_e_nem_calcula_embedding():
    c, _ = cache()
    assert c.buscar("qual o ramal do suporte?") is None
    assert c._embedder.chamadas == 0


def test_mesma_pergunta_com_outras_palavras_acha():
    c, _ = cache()
    c.guardar("qual o ramal do suporte?", "Ramal 2200.", ["ti-suporte.md"])
    achou = c.buscar("qual e o ramal do suporte de TI?")
    assert (achou.resposta, achou.fontes) == ("Ramal 2200.", ["ti-suporte.md"])


def test_pergunta_parecida_mas_diferente_nao_acha():
    c, _ = cache()
    c.guardar("qual o ramal do suporte?", "Ramal 2200.", [])
    assert c.buscar("qual o ramal do plantao da Atlas?") is None  # cosseno 0,8 < 0,95


def test_o_limiar_decide():
    c, _ = cache(limiar=0.75)
    c.guardar("qual o ramal do suporte?", "Ramal 2200.", [])
    assert c.buscar("qual o ramal do plantao da Atlas?").resposta == "Ramal 2200."  # o erro que o limiar baixo causa


def test_escolhe_a_mais_parecida():
    c, _ = cache(limiar=0.5)
    c.guardar("qual o ramal do plantao da Atlas?", "Ramal 2310.", [])
    c.guardar("qual o ramal do suporte?", "Ramal 2200.", [])
    c.guardar("como peco um monitor?", "Pelo portal.", [])
    assert c.buscar("qual e o ramal do suporte de TI?").resposta == "Ramal 2200."


def test_resposta_vencida_nao_vale_e_sai_da_lista():
    c, relogio = cache(validade=60)
    c.guardar("qual o ramal do suporte?", "Ramal 2200.", [])
    relogio.agora += 61
    c.guardar("como peco um monitor?", "Pelo portal.", [])
    assert c.buscar("qual o ramal do suporte?") is None
    assert [e.pergunta for e in c._entradas] == ["como peco um monitor?"]
