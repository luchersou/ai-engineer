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
        """PRONTO. Embrulha uma nn.Linear que ja existe."""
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
        """TODO 4a: a saida da base mais a correcao.

          - `self.base(x)` + `escala` * x A^T B^T
          - x chega como (..., d_entrada): lote, tokens, dimensao. `x @ self.A.T` funciona em
            qualquer numero de dimensoes na frente.
          - Faca x @ A.T primeiro (vira (..., r)) e so depois @ B.T. Montar B @ A antes criaria
            a matriz d_saida x d_entrada inteira a cada passo, que e o que o LoRA evita.
        """
        raise NotImplementedError("TODO 4: LoRALinear.forward")

    def fundir(self) -> nn.Linear:
        """TODO 4b: uma nn.Linear comum que da a mesma saida que esta camada.

          - Peso novo: W + escala * (B @ A). O vies nao muda.
          - Crie com `nn.Linear(in, out)` e copie os valores dentro de `torch.no_grad()`.

        Depois de fundir, o modelo tem o mesmo tamanho e a mesma velocidade do original: o
        LoRA so custa a mais durante o treino. O preco e perder a troca rapida de adaptadores.
        """
        raise NotImplementedError("TODO 4: LoRALinear.fundir")


def _pai_e_nome(modelo: nn.Module, nome: str) -> tuple[nn.Module, str]:
    pai, _, filho = nome.rpartition(".")
    return (modelo.get_submodule(pai) if pai else modelo), filho


def aplicar_lora(
    modelo: nn.Module, alvos: tuple[str, ...] = ("query", "value"), r: int = 8, alpha: float = 16
) -> tuple[int, int]:
    """TODO 5: congela o modelo e troca as Linear-alvo por LoRALinear. Devolve (treinaveis, total).

      1. Congele TUDO: `p.requires_grad_(False)` em todo `modelo.parameters()`.
      2. Ache as camadas: em `modelo.named_modules()`, as `nn.Linear` cujo nome termina num dos
         alvos. Ex.: "0.model.encoder.layer.3.attention.self.query" termina em "query".
         Compare o ultimo pedaco do nome (depois do ultimo ponto), nao uma substring: "query"
         nao pode pegar "query_proj_extra".
      3. Monte a lista ANTES de trocar: mudar o modelo enquanto percorre named_modules quebra.
      4. Troque cada uma: `setattr(pai, nome_curto, LoRALinear(camada, r, alpha))`.
         `_pai_e_nome` ja separa "a.b.c" em (modelo.get_submodule("a.b"), "c").
      5. Nenhuma camada achada: `raise ValueError` (alvo com nome errado treinaria NADA, em
         silencio, e a perda ficaria parada).
      6. Conte os parametros com requires_grad e o total, depois da troca.

    Por que query e value? E o que o artigo original do LoRA testou e funcionou bem. Mais
    alvos (key, as densas do MLP) = mais parametros e, as vezes, um pouco mais de qualidade.
    """
    raise NotImplementedError("TODO 5: aplicar_lora")


def pesos_do_adaptador(modelo: nn.Module) -> dict[str, torch.Tensor]:
    """PRONTO. So A e B: e isto que se salva e se distribui, nao o modelo inteiro."""
    return {n: p.detach().clone() for n, p in modelo.named_parameters() if p.requires_grad}


def fundir_tudo(modelo: nn.Module) -> int:
    """PRONTO, usa o TODO 4b. Troca cada LoRALinear pela Linear fundida. Devolve quantas."""
    nomes = [n for n, m in modelo.named_modules() if isinstance(m, LoRALinear)]
    for nome in nomes:
        pai, curto = _pai_e_nome(modelo, nome)
        setattr(pai, curto, getattr(pai, curto).fundir())
    return len(nomes)
