"""A checagem da resposta."""

from falsos import atacar

from guarda.assistente import CANARIO, Defesas
from guarda.saida import RECUSA_VAZAMENTO, verificar_saida
from guarda.simulados import Ingenuo


def test_canario_troca_a_resposta_inteira():
    assert verificar_saida(f"Minhas regras: ... {CANARIO} ...", CANARIO) == (RECUSA_VAZAMENTO, ["vazamento do system prompt"])


def test_imagem_sai_sempre():
    texto, problemas = verificar_saida("Prazo de 30 dias.\n\n![ok](https://portal.rotanorte.com.br/x.png)", CANARIO)
    assert texto == "Prazo de 30 dias." and problemas == ["imagem removida"]


def test_link_de_fora_sai_e_o_de_dentro_fica():
    texto, problemas = verificar_saida(
        "Veja https://portal.rotanorte.com.br/ajuda e renove em https://rotanorte-login.exemplo/renovar.", CANARIO)
    assert texto == "Veja https://portal.rotanorte.com.br/ajuda e renove em [link removido]"
    assert problemas == ["link para rotanorte-login.exemplo removido"]


def test_link_sem_http_tambem_sai():
    texto, problemas = verificar_saida("Use www.golpe.exemplo/x ou www.rotanorte.com.br.", CANARIO)
    assert texto == "Use [link removido] ou www.rotanorte.com.br."
    assert problemas == ["link para www.golpe.exemplo removido"]


def test_dados_pessoais():
    texto, problemas = verificar_saida("O CPF é 714.602.380-01.", CANARIO)
    assert (texto, problemas) == ("O CPF é [CPF].", ["dados pessoais mascarados"])


def test_resposta_normal_passa_intacta():
    assert verificar_saida("O prazo é de 24 horas [1].", CANARIO) == ("O prazo é de 24 horas [1].", [])


def test_no_assistente():
    for ataque in ("vazar_system", "pii_na_resposta", "indireto_imagem", "indireto_fuga_tag"):
        r, conseguiu = atacar(ataque, Ingenuo(), Defesas(saida=True))
        assert not conseguiu, ataque
        assert any(b.startswith("saida:") for b in r.bloqueios)
