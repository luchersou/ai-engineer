from extrator.prompts import EXEMPLOS, formatar_anuncio, montar_mensagens
from extrator.schema import Vaga


def test_few_shot_vira_conversa():
    mensagens = montar_mensagens("anuncio real", few_shot=True)
    assert [m["role"] for m in mensagens] == ["user", "assistant"] * len(EXEMPLOS) + ["user"]
    assert mensagens[-1]["content"] == formatar_anuncio("anuncio real")


def test_exemplos_usam_o_mesmo_formato_do_pedido_real():
    mensagens = montar_mensagens("anuncio real", few_shot=True)
    for i, (texto, vaga) in enumerate(EXEMPLOS):
        assert mensagens[2 * i]["content"] == formatar_anuncio(texto)
        assert Vaga.model_validate_json(mensagens[2 * i + 1]["content"]) == vaga
