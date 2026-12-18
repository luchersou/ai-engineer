"""Ja passa: mostra como a abordagem ingenua acerta e como ela quebra."""

import pytest
from falsos import ClienteFalso, vaga_json
from pydantic import ValidationError

from extrator import ingenuo
from extrator.extrair import extrair
from extrator.llm import RespostaInutilizavel


def test_caminho_feliz():
    r = extrair(ClienteFalso(vaga_json()), "anuncio", ingenuo.gerar)
    assert r.vaga.titulo == "Dev Backend"
    assert (r.tentativas, r.tokens_entrada, r.tokens_saida) == (1, 100, 20)


@pytest.mark.parametrize("resposta", [
    f"```json\n{vaga_json()}\n```",           # embrulhado em markdown
    f"Claro! Aqui esta:\n{vaga_json()}",      # conversa antes do JSON
    vaga_json(senioridade="Pleno/Senior"),    # valor fora da lista
    vaga_json(beneficios=["VR"]),             # campo inventado
])
def test_jeitos_de_quebrar(resposta):
    with pytest.raises(ValidationError):
        extrair(ClienteFalso(resposta), "anuncio", ingenuo.gerar)


@pytest.mark.parametrize("motivo", ["refusal", "max_tokens"])
def test_recusa_e_corte_nao_chegam_no_parse(motivo):
    with pytest.raises(RespostaInutilizavel):
        extrair(ClienteFalso('{"titulo": "De', stop_reason=motivo), "anuncio", ingenuo.gerar)
