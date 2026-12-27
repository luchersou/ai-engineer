"""LoRA escrito a mao, para ver que nao tem magica.

A ideia: em vez de mudar a matriz W (d_saida x d_entrada) inteira, aprender uma correcao de
posto baixo, B @ A, com A (r x d_entrada) e B (d_saida x r). Com d = 384 e r = 8, a camada tem
147 mil pesos e a correcao, 6 mil. W fica congelada.

    saida = W x + b  +  (alpha / r) * B (A x)
            ^^^^^^^     ^^^^^^^^^^^^^^^^^^^^^
            congelado   treinado

Na pratica se usa a biblioteca `peft`, que faz o mesmo com `LoraConfig` (comparacao no README).
"""

import math

import torch
from torch import nn


class LoRALinear(nn.Module):
    def __init__(self, base: nn.Linear, r: int = 8, alpha: float = 16) -> None:
        """Embrulha uma nn.Linear que ja existe."""
        super().__init__()
        self.base = base
        for p in base.parameters():
            p.requires_grad_(False)
        self.r = r
        self.escala = alpha / r  # trocar r nao muda o tamanho tipico da correcao
        # A comeca aleatoria (como uma Linear comum) e B comeca em ZERO: B @ A = 0, entao no
        # passo 0 a camada e identica a original. O treino parte do modelo base, nao de ruido.
        self.A = nn.Parameter(torch.empty(r, base.in_features))
        nn.init.kaiming_uniform_(self.A, a=math.sqrt(5))
        self.B = nn.Parameter(torch.zeros(base.out_features, r))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # x @ A.T primeiro (vira (..., r)) e so depois @ B.T. Montar B @ A antes criaria a matriz
        # d_saida x d_entrada inteira a cada passo, que e o que o LoRA evita.
        return self.base(x) + (x @ self.A.T @ self.B.T) * self.escala

    def fundir(self) -> nn.Linear:
        """Uma nn.Linear comum que da a mesma saida que esta camada: W + escala * B A.

        Depois de fundir, o modelo tem o mesmo tamanho e a mesma velocidade do original: o LoRA so
        custa a mais durante o treino. O preco e perder a troca rapida de adaptadores.
        """
        vies = self.base.bias is not None
        nova = nn.Linear(self.base.in_features, self.base.out_features, bias=vies)
        with torch.no_grad():
            nova.weight.copy_(self.base.weight + self.escala * (self.B @ self.A))
            if vies:
                nova.bias.copy_(self.base.bias)
        return nova


def _pai_e_nome(modelo: nn.Module, nome: str) -> tuple[nn.Module, str]:
    pai, _, filho = nome.rpartition(".")
    return (modelo.get_submodule(pai) if pai else modelo), filho


def aplicar_lora(
    modelo: nn.Module, alvos: tuple[str, ...] = ("query", "value"), r: int = 8, alpha: float = 16,
    semente: int = 0,
) -> tuple[int, int]:
    """Congela o modelo e troca as Linear-alvo por LoRALinear. Devolve (treinaveis, total).

    Por que query e value? E o que o artigo original do LoRA testou e funcionou bem. Mais
    alvos (key, as densas do MLP) = mais parametros e, as vezes, um pouco mais de qualidade.
    """
    # A matriz A e sorteada AQUI, antes do treino. Sem semente, cada execucao parte de um A diferente,
    # e a diferenca entre duas execucoes iguais passa por efeito do que voce mudou.
    torch.manual_seed(semente)
    for p in modelo.parameters():
        p.requires_grad_(False)
    # A lista fica pronta ANTES de trocar: mudar o modelo enquanto percorre named_modules quebra.
    # Compara o ultimo pedaco do nome, nao uma substring: "query" nao pode pegar "query_proj_extra".
    trocar = [
        nome
        for nome, modulo in modelo.named_modules()
        if isinstance(modulo, nn.Linear) and nome.rpartition(".")[2] in alvos
    ]
    if not trocar:
        # Alvo com nome errado treinaria NADA, em silencio, e a perda ficaria parada.
        raise ValueError(f"nenhuma nn.Linear com nome terminado em {alvos}")
    for nome in trocar:
        pai, curto = _pai_e_nome(modelo, nome)
        setattr(pai, curto, LoRALinear(getattr(pai, curto), r, alpha))
    return (
        sum(p.numel() for p in modelo.parameters() if p.requires_grad),
        sum(p.numel() for p in modelo.parameters()),
    )


def pesos_do_adaptador(modelo: nn.Module) -> dict[str, torch.Tensor]:
    """So A e B: e isto que se salva e se distribui, nao o modelo inteiro."""
    return {n: p.detach().clone() for n, p in modelo.named_parameters() if p.requires_grad}


def fundir_tudo(modelo: nn.Module) -> int:
    """Troca cada LoRALinear pela Linear fundida. Devolve quantas."""
    nomes = [n for n, m in modelo.named_modules() if isinstance(m, LoRALinear)]
    for nome in nomes:
        pai, curto = _pai_e_nome(modelo, nome)
        setattr(pai, curto, getattr(pai, curto).fundir())
    return len(nomes)
