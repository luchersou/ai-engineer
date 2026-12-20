"""TODO 3: perda_contrastiva (e o laco de treino, que depende dela)."""

import math

import pytest
import torch
import torch.nn.functional as F
from falsos import ModeloFalso

from ajuste.dados import Par
from ajuste.treino import perda_contrastiva, treinar


def test_bate_com_a_conta_a_mao():
    q = torch.tensor([[1.0, 0.0], [0.0, 2.0]])  # sem normalizar de proposito
    p = torch.tensor([[3.0, 0.0], [1.0, 1.0]])
    cos = torch.tensor([[1.0, 1 / math.sqrt(2)], [0.0, 1 / math.sqrt(2)]])  # linha: consulta; coluna: trecho
    esperado = F.cross_entropy(cos * 20, torch.tensor([0, 1]))
    assert perda_contrastiva(q, p).item() == pytest.approx(esperado.item(), abs=1e-5)


def test_negativos_entram_como_colunas_a_mais():
    q = torch.tensor([[1.0, 0.0], [0.0, 1.0]])
    p = q.clone()
    n = torch.tensor([[0.0, 1.0], [1.0, 0.0]])  # cada negativo e igual ao positivo do OUTRO
    sem, com = perda_contrastiva(q, p), perda_contrastiva(q, p, n)
    assert com.item() > sem.item()
    notas = torch.tensor([[1.0, 0.0, 0.0, 1.0], [0.0, 1.0, 1.0, 0.0]]) * 20
    assert com.item() == pytest.approx(F.cross_entropy(notas, torch.tensor([0, 1])).item(), abs=1e-5)


def test_escala():
    q, p = torch.eye(3), torch.eye(3)
    assert perda_contrastiva(q, p, escala=20).item() < perda_contrastiva(q, p, escala=1).item()


def test_gradiente_chega_nas_entradas():
    q = torch.randn(4, 8, requires_grad=True)
    perda_contrastiva(q, torch.randn(4, 8), torch.randn(4, 8)).backward()
    assert q.grad is not None and q.grad.abs().sum() > 0


def test_o_laco_de_treino_baixa_a_perda():
    pares = [
        Par(f"pergunta sobre assunto {i}", f"trecho que fala do assunto {i} tema{i}", f"outro texto {i + 1} tema{i + 1}")
        for i in range(12)
    ]
    rel = treinar(ModeloFalso(), pares, epocas=8, lote=4, taxa=0.05, aviso=lambda _: None)
    assert rel.perdas[-1] < rel.perdas[0]
    assert rel.treinaveis == rel.total > 0
