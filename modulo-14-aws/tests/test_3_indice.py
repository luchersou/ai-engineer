"""TODO 3: carregar o indice do S3 (ou do disco), uma vez por container."""

import boto3
import pytest
from falsos import CREDENCIAIS, indice_pequeno
from moto import mock_aws

from rag_aws import indice as modulo
from rag_aws.indice import carregar, salvar


@pytest.fixture(autouse=True)
def cache_limpo():
    modulo._CACHE.clear()
    yield
    modulo._CACHE.clear()


@pytest.fixture
def s3():
    with mock_aws():  # um S3 de mentira na memoria (moto)
        cliente = boto3.client("s3", **CREDENCIAIS)
        cliente.create_bucket(Bucket="rag")
        yield cliente


def test_do_s3(s3):
    salvar(indice_pequeno(), "s3://rag/indice/rag.npz", s3)
    i = carregar("s3://rag/indice/rag.npz", s3)
    assert i.referencias == indice_pequeno().referencias


def test_segunda_vez_nao_vai_ao_s3(s3):
    salvar(indice_pequeno(), "s3://rag/indice/rag.npz", s3)
    primeiro = carregar("s3://rag/indice/rag.npz", s3)
    s3.delete_object(Bucket="rag", Key="indice/rag.npz")
    assert carregar("s3://rag/indice/rag.npz", s3) is primeiro


def test_do_disco(tmp_path):
    caminho = str(tmp_path / "indice.npz")
    salvar(indice_pequeno(), caminho)
    assert carregar(caminho).embedder == "palavras/512"


def test_handler_recusa_indice_de_outro_embedder(tmp_path, monkeypatch):
    from rag_aws import handler

    caminho = str(tmp_path / "indice.npz")
    salvar(indice_pequeno(), caminho)  # feito com "palavras"
    monkeypatch.setenv("INDICE", caminho)
    monkeypatch.setenv("EMBEDDER", "titan")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")  # na Lambda, a AWS preenche
    handler.usar(None)
    with pytest.raises(RuntimeError, match="palavras"):
        handler.dependencias()
    handler.usar(None)
