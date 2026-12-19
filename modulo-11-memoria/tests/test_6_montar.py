"""TODO 6: a requisicao, e o chatbot inteiro em volta dela."""

import copy
import json

from falsos import ClienteFalso, EmbedderFalso, json_resposta, resposta

from chatbot import chatbot as modulo_chatbot
from chatbot.chatbot import Chatbot
from chatbot.contexto import SYSTEM_FIXO, montar
from chatbot.extracao import criar_extrator, criar_resumidor
from chatbot.longo import Memoria
from chatbot.sessoes import Sessoes, Turno


def texto(t):
    return {"type": "text", "text": t}


def turno(pergunta, resp):
    return Turno({"role": "user", "content": [texto(pergunta)]}, {"role": "assistant", "content": resp})


def test_primeira_pergunta():
    req, nova = montar("", [], "<memoria>\nPerfil:\n- nome: Ana\n</memoria>", "oi")
    assert req["system"] == [{"type": "text", "text": SYSTEM_FIXO, "cache_control": {"type": "ephemeral"}}]
    assert req["cache_control"] == {"type": "ephemeral"}
    assert nova == {"role": "user", "content": [texto("<memoria>\nPerfil:\n- nome: Ana\n</memoria>"), texto("oi")]}
    assert req["messages"] == [nova]


def test_sem_memoria_so_a_pergunta():
    _, nova = montar("", [], "", "oi")
    assert nova["content"] == [texto("oi")]


def test_turnos_guardados_entram_sem_alteracao():
    ts = [turno("a", "ra"), turno("b", "rb")]
    req, nova = montar("", ts, "", "c")
    assert req["messages"] == [ts[0].usuario, ts[0].assistente, ts[1].usuario, ts[1].assistente, nova]


def test_resumo_sem_turnos_vai_na_mensagem_nova():
    _, nova = montar("falaram de VPN", [], "<memoria>m</memoria>", "e agora?")
    assert nova["content"] == [texto("<resumo>\nfalaram de VPN\n</resumo>"), texto("<memoria>m</memoria>"), texto("e agora?")]


def test_resumo_com_turnos_vai_no_comeco_sem_estragar_o_guardado():
    ts = [turno("a", "ra")]
    guardado = copy.deepcopy(ts)
    req, nova = montar("falaram de VPN", ts, "", "b")
    assert req["messages"][0]["content"] == [texto("<resumo>\nfalaram de VPN\n</resumo>"), texto("a")]
    assert nova["content"] == [texto("b")]
    assert ts == guardado  # o Turno guardado nao mudou


# --- O chatbot inteiro ------------------------------------------------------------------------

VETORES = {"Usa a VPN de casa": [1, 0], "a VPN caiu": [0.9, 0.1], "oi": [0, 1], "qual o ramal?": [0.1, 1], "e o meu nome?": [0, 1]}
NADA = json_resposta({"perfil": [], "lembrancas": []})


def bot(tmp_path, cliente):
    memoria = Memoria(tmp_path / "m.sqlite", EmbedderFalso(VETORES))
    sessoes = Sessoes(tmp_path / "s.sqlite")
    return Chatbot(cliente, memoria, sessoes, criar_extrator(cliente), criar_resumidor(cliente)), memoria, sessoes


def requisicoes(cliente):
    return [kw for nome, kw in cliente.chamadas if nome == "beta.messages"]


def test_a_conversa_so_cresce_no_fim(tmp_path):
    """A 2a requisicao comeca com os MESMOS bytes da 1a. E isso que faz o cache acertar."""
    cliente = ClienteFalso(resposta("Oi!"), NADA, resposta("Ramal 2200."), NADA)
    b, _, sessoes = bot(tmp_path, cliente)
    sessao = sessoes.nova("ana")
    b.responder(sessao, "oi")
    b.responder(sessao, "qual o ramal?")
    primeira, segunda = requisicoes(cliente)
    assert json.dumps(segunda["system"]) == json.dumps(primeira["system"])
    n = len(primeira["messages"])
    assert json.dumps(segunda["messages"][:n]) == json.dumps(primeira["messages"])
    assert segunda["messages"][n] == {"role": "assistant", "content": "Oi!"}


def test_lembra_entre_sessoes(tmp_path):
    cliente = ClienteFalso(
        resposta("Prazer, Ana!"), json_resposta({"perfil": [{"chave": "nome", "valor": "Ana"}], "lembrancas": ["Usa a VPN de casa"]}),
        resposta("Ana, reconecte a VPN."), NADA,
    )
    b, memoria, sessoes = bot(tmp_path, cliente)
    r = b.responder(sessoes.nova("ana"), "oi")
    assert r.aprendeu == ["nome: Ana", "Usa a VPN de casa"]

    r = b.responder(sessoes.nova("ana"), "a VPN caiu")  # sessao NOVA: nenhum turno antigo
    nova = requisicoes(cliente)[1]["messages"]
    assert len(nova) == 1
    assert "nome: Ana" in nova[0]["content"][0]["text"] and "Usa a VPN de casa" in nova[0]["content"][0]["text"]
    assert r.lembrancas_usadas == ["Usa a VPN de casa"]


def test_conversa_longa_compacta(tmp_path, monkeypatch):
    monkeypatch.setattr(modulo_chatbot, "LIMITE_CONVERSA", 30)
    monkeypatch.setattr(modulo_chatbot, "MANTER_RECENTES", 10)
    longa = "x" * 70  # ~20 tokens
    cliente = ClienteFalso(
        resposta(longa), NADA, resposta(longa), NADA,
        resposta("- conversaram sobre x"),  # o resumidor
        resposta("seu nome nao sei"), NADA,
    )
    b, _, sessoes = bot(tmp_path, cliente)
    sessao = sessoes.nova("ana")
    b.responder(sessao, "oi")
    b.responder(sessao, "qual o ramal?")
    r = b.responder(sessao, "e o meu nome?")
    assert r.compactou and sessao.resumo == "- conversaram sobre x"
    ultima = requisicoes(cliente)[-1]["messages"]
    assert ultima[0]["content"][0] == texto("<resumo>\n- conversaram sobre x\n</resumo>")
    assert Sessoes(tmp_path / "s.sqlite").ultima("ana").resumo == "- conversaram sobre x"
