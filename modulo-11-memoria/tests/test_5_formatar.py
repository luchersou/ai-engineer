"""TODO 5: o bloco <memoria>, com bytes estaveis."""

from chatbot.contexto import formatar_memoria


def test_completo():
    assert formatar_memoria({"nome": "Ana", "filial": "Curitiba"}, ["Prefere topicos", "Usa VPN"]) == (
        "<memoria>\nPerfil:\n- filial: Curitiba\n- nome: Ana\nLembrancas:\n- Prefere topicos\n- Usa VPN\n</memoria>"
    )


def test_mesma_informacao_mesmos_bytes():
    assert formatar_memoria({"nome": "Ana", "cargo": "analista"}, []) == formatar_memoria({"cargo": "analista", "nome": "Ana"}, [])


def test_so_perfil_ou_so_lembrancas():
    assert formatar_memoria({"nome": "Ana"}, []) == "<memoria>\nPerfil:\n- nome: Ana\n</memoria>"
    assert formatar_memoria({}, ["Usa VPN"]) == "<memoria>\nLembrancas:\n- Usa VPN\n</memoria>"


def test_nada_e_nada():
    assert formatar_memoria({}, []) == ""
