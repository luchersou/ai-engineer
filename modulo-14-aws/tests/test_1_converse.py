"""TODO 1: a geracao pela Converse API do Bedrock."""

import pytest
from botocore.exceptions import ClientError
from falsos import bedrock_roteirizado, resposta_converse

from rag_aws.bedrock import ErroProvedor, Resposta, gerar

MODELO = "anthropic.claude-opus-5-5"


def test_pedido_e_resposta():
    cliente, stub = bedrock_roteirizado()
    stub.add_response("converse", resposta_converse({"text": "Ramal 2200 [1]."}), {
        "modelId": MODELO,
        "system": [{"text": "regras"}],
        "messages": [{"role": "user", "content": [{"text": "trechos + pergunta"}]}],
        "inferenceConfig": {"maxTokens": 1500},
    })
    with stub:
        assert gerar(cliente, MODELO, "regras", "trechos + pergunta") == Resposta("Ramal 2200 [1].", MODELO, 120, 30)


def test_pula_o_raciocinio_e_junta_os_textos():
    cliente, stub = bedrock_roteirizado()
    blocos = [{"reasoningContent": {"reasoningText": {"text": "pensando...", "signature": "x"}}},
              {"text": "Ramal "}, {"text": "2200."}]
    stub.add_response("converse", resposta_converse(*blocos))
    with stub:
        assert gerar(cliente, MODELO, "s", "c").texto == "Ramal 2200."


def test_filtro_de_conteudo_nao_e_erro():
    cliente, stub = bedrock_roteirizado()
    stub.add_response("converse", resposta_converse({"text": ""}, parada="content_filtered"))
    with stub:
        assert gerar(cliente, MODELO, "s", "c").texto == "Não posso responder a essa pergunta."


@pytest.mark.parametrize("codigo", ["ThrottlingException", "ServiceUnavailableException", "ModelTimeoutException"])
def test_erro_temporario_vira_erro_de_provedor(codigo):
    cliente, stub = bedrock_roteirizado()
    stub.add_client_error("converse", service_error_code=codigo, http_status_code=429)
    with stub, pytest.raises(ErroProvedor, match=codigo):
        gerar(cliente, MODELO, "s", "c")


def test_sem_acesso_ao_modelo_explica_o_que_fazer():
    cliente, stub = bedrock_roteirizado()
    stub.add_client_error("converse", service_error_code="AccessDeniedException", http_status_code=403)
    with stub, pytest.raises(ErroProvedor, match="console"):
        gerar(cliente, MODELO, "s", "c")


def test_pedido_invalido_e_bug_e_sobe():
    cliente, stub = bedrock_roteirizado()
    stub.add_client_error("converse", service_error_code="ValidationException", http_status_code=400)
    with stub, pytest.raises(ClientError):
        gerar(cliente, MODELO, "s", "c")
