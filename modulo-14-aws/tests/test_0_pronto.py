"""Ja passa: indice, embedder por palavras, o RAG, o modo local e os ARNs do IAM."""

import numpy as np
from falsos import TEXTOS, indice_pequeno

from infra.pilha import arns_do_modelo
from rag_aws.bedrock import Resposta
from rag_aws.embedders import EmbedderPalavras, criar_embedder
from rag_aws.handler import eco
from rag_aws.indexar import trechos
from rag_aws.indice import Indice, separar_uri
from rag_aws.local import evento
from rag_aws.rag import NAO_SEI, montar, responder


def test_indice_ida_e_volta_em_bytes():
    i = indice_pequeno()
    j = Indice.de_bytes(i.para_bytes())
    assert (j.referencias, j.textos, j.embedder) == (i.referencias, i.textos, i.embedder)
    assert np.allclose(j.vetores, i.vetores)


def test_embedder_por_palavras():
    e = EmbedderPalavras()
    v = e.consulta("Qual o ramal do suporte?")
    assert v.shape == (512,) and np.isclose(np.linalg.norm(v), 1)
    assert np.array_equal(v, e.consulta("qual O RAMAL do suporte"))  # sem diferenca de caixa
    assert np.array_equal(e.consulta("Farmácias"), e.consulta("farmacias"))  # nem de acento


def test_busca():
    i, e = indice_pequeno(), EmbedderPalavras()
    assert i.buscar(e.consulta("Qual o ramal do suporte?"), 1)[0][0] == "ti-suporte.md, Atendimento"


def test_responder_monta_o_prompt_e_devolve_as_fontes():
    pedidos = []

    def gerar(system, conteudo):
        pedidos.append(conteudo)
        return Resposta("Ramal 2200 [1].", "fake", 300, 8)

    r = responder("Qual o ramal do suporte?", indice_pequeno(), EmbedderPalavras(), gerar, k=1)
    assert (r.resposta, r.fontes, r.entrada, r.saida) == ("Ramal 2200 [1].", ["ti-suporte.md, Atendimento"], 300, 8)
    assert pedidos[0].startswith('<fonte id="1" origem="ti-suporte.md, Atendimento">')
    assert pedidos[0].endswith("Pergunta: Qual o ramal do suporte?")


def test_pergunta_sem_nada_parecido_nem_chama_o_modelo():
    def gerar(system, conteudo):
        raise AssertionError("nao devia chamar")

    r = responder("bolo de cenoura com chocolate", indice_pequeno(), EmbedderPalavras(), gerar)
    assert (r.resposta, r.modelo) == (NAO_SEI, "nenhum")


def test_eco():
    conteudo = montar("x", [("a.md", "## Titulo\n\nPrimeira frase. Segunda.", 0.9)])
    assert eco("", conteudo).texto == "Segundo a fonte [1]: Primeira frase."


def test_indexar_pula_secao_so_com_titulo():
    lista = trechos()
    assert len(lista) > 30
    assert all(any(l.strip() and not l.startswith("#") for l in t.splitlines()) for _, t in lista)


def test_evento_do_modo_local():
    ev = evento("POST", "/perguntar", b'{"pergunta": "oi"}', {"Content-Type": "application/json"})
    assert ev["requestContext"]["http"] == {"method": "POST", "path": "/perguntar", "sourceIp": "127.0.0.1"}
    assert ev["isBase64Encoded"] and ev["headers"]["content-type"] == "application/json"


def test_uri_s3():
    assert separar_uri("s3://meu-bucket/indice/rag.npz") == ("meu-bucket", "indice/rag.npz")


def test_arns():
    assert arns_do_modelo("anthropic.claude-opus-5-5", "us-east-1", "123") == [
        "arn:aws:bedrock:us-east-1::foundation-model/anthropic.claude-opus-5-5"]
    assert arns_do_modelo("us.anthropic.claude-opus-5-5", "us-east-1", "123") == [
        "arn:aws:bedrock:us-east-1:123:inference-profile/us.anthropic.claude-opus-5-5",
        "arn:aws:bedrock:*::foundation-model/anthropic.claude-opus-5-5"]


def test_criar_embedder_desconhecido():
    import pytest

    with pytest.raises(ValueError):
        criar_embedder("openai")
    assert len(TEXTOS) == 3
