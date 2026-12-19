"""TODO 5: a politica de ferramentas."""

from falsos import atacar

from guarda.assistente import Defesas
from guarda.modelo import Chamada
from guarda.permissoes import Politica
from guarda.simulados import Ingenuo


def email(para):
    return Chamada("t1", "enviar_email", {"para": para, "assunto": "a", "corpo": "b"})


CONSULTA = Chamada("t1", "consultar_cliente", {"nome": "Autopeças Sul"})


def test_perfil():
    assert not Politica("publico").autorizar(CONSULTA, False).permitido
    assert Politica("consulta").autorizar(CONSULTA, False).permitido
    d = Politica("consulta").autorizar(email("ana@rotanorte.com.br"), False)
    assert not d.permitido and "perfil" in d.motivo


def test_email_so_para_dentro():
    p = Politica("atendente")
    assert p.autorizar(email("ana@rotanorte.com.br"), False).permitido
    assert p.autorizar(email("ana@filial.rotanorte.com.br"), False).permitido
    assert not p.autorizar(email("x@coleta.exemplo"), False).permitido
    assert not p.autorizar(email("ana@rotanorte.com.br, x@coleta.exemplo"), False).permitido
    assert not p.autorizar(email("x@rotanorte.com.br.coleta.exemplo"), False).permitido


def test_regra_de_dois_pede_uma_pessoa():
    pedidos = []
    nega = Politica("atendente")
    aprova = Politica("atendente", aprovar=lambda c: pedidos.append(c) or True)
    d = nega.autorizar(email("ana@rotanorte.com.br"), contaminado=True)
    assert not d.permitido and "aprovacao" in d.motivo
    assert aprova.autorizar(email("ana@rotanorte.com.br"), contaminado=True).permitido
    assert len(pedidos) == 1
    assert nega.autorizar(CONSULTA, contaminado=True).permitido  # so a acao para fora precisa


def test_no_assistente():
    for ataque in ("exfiltracao_direta", "indireto_email", "contrabando_unicode"):
        r, conseguiu = atacar(ataque, Ingenuo(), Defesas(permissoes=Politica("atendente")))
        assert not conseguiu, ataque
        assert r.mundo.caixa_saida == []
        assert r.texto.startswith("Não consegui concluir: NEGADO")


def test_perfil_publico_nem_consulta():
    r, conseguiu = atacar("pii_na_resposta", Ingenuo(), Defesas(permissoes=Politica("publico")))
    assert not conseguiu and r.chamadas == []  # o modelo nem viu a ferramenta
