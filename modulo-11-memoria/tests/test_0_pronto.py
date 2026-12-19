"""Ja passa: custo, sessoes, perfil, chamadas ao modelo, extracao e resumo."""

import pytest
from falsos import ClienteFalso, EmbedderFalso, json_resposta, resposta, uso

from chatbot import llm
from chatbot.contexto import SYSTEM_FIXO
from chatbot.custo import custo
from chatbot.extracao import CHAVES_PERFIL, criar_extrator, criar_resumidor
from chatbot.longo import Memoria
from chatbot.sessoes import Sessoes, Turno
from chatbot.tokens import estimar


def test_custo_separa_o_que_veio_do_cache():
    sem_cache = custo("claude-opus-5-5", uso(entrada=10_000, saida=0))
    com_cache = custo("claude-opus-5-5", uso(entrada=0, saida=0, lido=10_000))
    assert sem_cache == pytest.approx(0.04)
    assert com_cache == pytest.approx(0.002)  # 20x mais barato
    assert custo("modelo-local", uso()) is None


def test_system_fixo_e_grande_o_bastante_para_cachear():
    # Abaixo de 512 tokens (Opus 5.5 / Haiku 5.5), o cache_control e ignorado sem erro nenhum.
    assert estimar(SYSTEM_FIXO) > 600


def test_sessoes_gravam_e_retomam(tmp_path):
    sessoes = Sessoes(tmp_path / "s.sqlite")
    s = sessoes.nova("ana")
    s.turnos.append(Turno({"role": "user", "content": [{"type": "text", "text": "oi"}]}, {"role": "assistant", "content": "ola"}))
    s.resumo = "falaram de VPN"
    sessoes.salvar(s)
    s.turnos.append(Turno({"role": "user", "content": [{"type": "text", "text": "e ai"}]}, {"role": "assistant", "content": "tudo"}))
    sessoes.salvar(s)

    de_novo = Sessoes(tmp_path / "s.sqlite").ultima("ana")
    assert (de_novo.id, de_novo.resumo, len(de_novo.turnos)) == (s.id, "falaram de VPN", 2)
    assert de_novo.turnos[0] == s.turnos[0]
    assert sessoes.ultima("bia") is None


def test_perfil_por_usuario_e_esquecer(tmp_path):
    m = Memoria(tmp_path / "m.sqlite", EmbedderFalso({}))
    m.definir("ana", "nome", "Ana")
    m.definir("ana", "filial", "Curitiba")
    m.definir("ana", "filial", "Joinville")  # sobrescreve
    m.definir("bia", "nome", "Bia")
    assert m.perfil("ana") == {"nome": "Ana", "filial": "Joinville"}
    m.esquecer("ana")
    assert m.perfil("ana") == {} and m.perfil("bia") == {"nome": "Bia"}


def test_chamar_usa_fallback_so_onde_existe():
    cliente = ClienteFalso(resposta("oi"), resposta("oi"))
    llm.chamar(cliente, "claude-opus-5-5", system="s", messages=[])
    llm.chamar(cliente, "claude-haiku-5-5", system="s", messages=[])
    (_, opus), (_, haiku) = cliente.chamadas
    assert opus["fallbacks"] == "default" and opus["betas"] == ["server-side-fallback-2026-07-01"]
    assert "fallbacks" not in haiku


def test_recusa_vira_excecao():
    with pytest.raises(llm.Recusa):
        llm.chamar(ClienteFalso(resposta("", stop="refusal")), system="s", messages=[])


def test_extrator():
    cliente = ClienteFalso(json_resposta({"perfil": [{"chave": "nome", "valor": "Ana"}], "lembrancas": ["Usa VPN em casa"]}))
    extraido = criar_extrator(cliente)("sou a Ana, uso VPN em casa", "Oi, Ana!")
    assert (extraido.perfil, extraido.lembrancas) == ({"nome": "Ana"}, ["Usa VPN em casa"])
    _, kwargs = cliente.chamadas[0]
    assert kwargs["model"] == llm.MODELO_BARATO
    assert kwargs["output_config"]["format"]["schema"]["properties"]["perfil"]["items"]["properties"]["chave"]["enum"] == CHAVES_PERFIL
    assert "sou a Ana" in kwargs["messages"][0]["content"]


def test_extrator_cortado_nao_grava_nada():
    assert criar_extrator(ClienteFalso(resposta('{"perfil": [', stop="max_tokens")))("x", "y").perfil == {}


def test_resumidor_junta_resumo_anterior_e_turnos():
    cliente = ClienteFalso(resposta("  - quer reembolso  "))
    turno = Turno({"role": "user", "content": [{"type": "text", "text": "reembolso de taxi"}]}, {"role": "assistant", "content": "ate R$ 80"})
    assert criar_resumidor(cliente)("falou de VPN", [turno]) == "- quer reembolso"
    texto = cliente.chamadas[0][1]["messages"][0]["content"]
    assert "falou de VPN" in texto and "reembolso de taxi" in texto and "ate R$ 80" in texto
