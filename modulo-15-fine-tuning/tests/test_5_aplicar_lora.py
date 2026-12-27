"""aplicar_lora e fundir_tudo."""

import pytest
import torch
from falsos import MiniBert
from torch import nn

from ajuste.lora import LoRALinear, aplicar_lora, fundir_tudo


def test_troca_so_os_alvos():
    m = MiniBert(d=8, camadas=2)
    aplicar_lora(m, alvos=("query", "value"), r=2)
    for camada in m.encoder.layer:
        a = camada.attention.self
        assert isinstance(a.query, LoRALinear) and isinstance(a.value, LoRALinear)
        assert type(a.key) is nn.Linear and type(camada.saida) is nn.Linear
        assert type(a.query_extra) is nn.Linear  # termina em "extra"


def test_conta_parametros():
    m = MiniBert(d=8, camadas=2)
    total_antes = sum(p.numel() for p in m.parameters())
    treinaveis, total = aplicar_lora(m, alvos=("query", "value"), r=2)
    assert treinaveis == 2 * 2 * (2 * 8 + 8 * 2)  # camadas x alvos x (A + B)
    assert total == total_antes + treinaveis


def test_congela_todo_o_resto():
    m = MiniBert()
    aplicar_lora(m)
    livres = {n.rpartition(".")[2] for n, p in m.named_parameters() if p.requires_grad}
    assert livres == {"A", "B"}


def test_saida_nao_muda_no_inicio():
    m, x = MiniBert(), torch.randn(3, 8)
    antes = m(x)
    aplicar_lora(m)
    assert torch.allclose(m(x), antes)


def test_a_mesma_semente_da_o_mesmo_ponto_de_partida():
    def sorteado(semente, antes):
        torch.manual_seed(antes)  # o que rodou antes nao pode mudar o resultado
        m = MiniBert()
        aplicar_lora(m, semente=semente)
        return next(p for n, p in m.named_parameters() if n.endswith(".A"))

    assert torch.equal(sorteado(0, antes=1), sorteado(0, antes=2))
    assert not torch.equal(sorteado(0, antes=1), sorteado(1, antes=1))


def test_alvo_inexistente_e_erro():
    with pytest.raises(ValueError):
        aplicar_lora(MiniBert(), alvos=("q_proj",))


def test_fundir_tudo_volta_para_linear_com_a_mesma_saida():
    m, x = MiniBert(), torch.randn(3, 8)
    aplicar_lora(m)
    with torch.no_grad():
        for n, p in m.named_parameters():
            if n.endswith(".B"):
                p.normal_()
    treinado = m(x)
    assert fundir_tudo(m) == 4
    assert not any(isinstance(c, LoRALinear) for c in m.modules())
    assert torch.allclose(m(x), treinado, atol=1e-5)
