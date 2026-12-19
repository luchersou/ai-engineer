"""TODO 5: o minimo de permissao para a Lambda (confere o template do CloudFormation)."""

import json

from aws_cdk.assertions import Match


def declaracoes(template):
    politicas = template.find_resources("AWS::IAM::Policy")
    return [d for p in politicas.values() for d in p["Properties"]["PolicyDocument"]["Statement"]]


def acoes(d):
    return d["Action"] if isinstance(d["Action"], list) else [d["Action"]]


def test_s3_so_leitura_e_so_o_indice(sintetizar):
    t = sintetizar()
    s3 = [d for d in declaracoes(t) if any(a.startswith("s3:") for a in acoes(d))]
    assert s3, "a Lambda precisa ler o indice"
    todas = [a for d in s3 for a in acoes(d)]
    assert all(a.split(":")[1].startswith(("Get", "List")) for a in todas)
    assert "/indice/*" in json.dumps(s3)


def test_eco_e_palavras_nao_tocam_no_bedrock(sintetizar):
    t = sintetizar(gerador="eco", embedder="palavras")
    assert not any(a.startswith("bedrock:") for d in declaracoes(t) for a in acoes(d))


def test_bedrock_so_nos_modelos_usados(sintetizar):
    t = sintetizar(gerador="bedrock", embedder="titan")
    bedrock = [d for d in declaracoes(t) if any(a.startswith("bedrock:") for a in acoes(d))]
    assert len(bedrock) == 1
    assert acoes(bedrock[0]) == ["bedrock:InvokeModel"]
    assert sorted(bedrock[0]["Resource"]) == [
        "arn:aws:bedrock:us-east-1::foundation-model/amazon.titan-embed-text-v2:0",
        "arn:aws:bedrock:us-east-1::foundation-model/anthropic.claude-opus-5-5",
    ]


def test_so_gerador_bedrock(sintetizar):
    t = sintetizar(gerador="bedrock", embedder="palavras")
    t.has_resource_properties("AWS::IAM::Policy", {"PolicyDocument": {"Statement": Match.array_with([
        Match.object_like({"Action": "bedrock:InvokeModel",
                           "Resource": "arn:aws:bedrock:us-east-1::foundation-model/anthropic.claude-opus-5-5"}),
    ])}})
