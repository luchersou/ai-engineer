"""TODO 4: LoRALinear.forward e fundir."""

import torch
from torch import nn

from ajuste.lora import LoRALinear


def _camada() -> LoRALinear:
    torch.manual_seed(0)
    c = LoRALinear(nn.Linear(6, 4), r=2, alpha=6)
    with torch.no_grad():
        c.B.normal_()  # como se ja tivesse treinado
    return c


def test_no_inicio_e_igual_a_base():
    base = nn.Linear(6, 4)
    x = torch.randn(3, 6)
    assert torch.allclose(LoRALinear(base)(x), base(x))


def test_formula():
    c, x = _camada(), torch.randn(3, 6)
    esperado = c.base(x) + 3.0 * x @ (c.B @ c.A).T
    assert torch.allclose(c(x), esperado, atol=1e-5)


def test_aceita_lote_e_tokens():
    c = _camada()
    x = torch.randn(2, 5, 6)
    assert c(x).shape == (2, 5, 4)
    assert torch.allclose(c(x)[1, 3], c(x[1, 3]), atol=1e-5)


def test_gradiente_so_em_A_e_B():
    c = _camada()
    c(torch.randn(3, 6)).sum().backward()
    assert c.A.grad is not None and c.B.grad is not None
    assert c.base.weight.grad is None


def test_fundir_da_a_mesma_saida():
    c, x = _camada(), torch.randn(3, 6)
    fundida = c.fundir()
    assert type(fundida) is nn.Linear
    assert torch.allclose(fundida(x), c(x), atol=1e-5)
    assert torch.equal(fundida.bias, c.base.bias)
