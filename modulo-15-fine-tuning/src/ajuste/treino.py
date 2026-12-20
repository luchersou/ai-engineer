"""O laco de treino, sem framework: perda, lotes, otimizador.

O sentence-transformers tem o `SentenceTransformerTrainer`, que faz tudo isto (e mais) com uma
chamada. Escrito a mao, cabe numa tela e da para ver cada passo. Comparacao no README.
"""

import random
import time
from dataclasses import dataclass, field

import torch
import torch.nn.functional as F

from .dados import Par


def perda_contrastiva(
    consultas: torch.Tensor, positivos: torch.Tensor, negativos: torch.Tensor | None = None, escala: float = 20.0
) -> torch.Tensor:
    """TODO 3: a "Multiple Negatives Ranking Loss", com negativos do proprio lote.

    Entradas: n consultas, os n positivos delas (mesma ordem) e, opcional, n negativos. Vetores
    sem normalizar, formato (n, d).

      1. Normalize tudo (`F.normalize(x, dim=-1)`): o produto escalar vira cosseno.
      2. Candidatos: os positivos, seguidos dos negativos (se houver) -> (n, n) ou (2n, d).
      3. Notas: consultas @ candidatos.T, vezes `escala` -> (n, n) ou (n, 2n).
      4. A linha i e uma classificacao: "qual candidato e o meu?". A resposta certa e a coluna i.
         `F.cross_entropy(notas, torch.arange(n))`.

    O truque: o positivo de uma pergunta e o negativo de todas as outras do lote. Com lote 16,
    cada pergunta ve 15 negativos de graca (31 com os hard negatives), sem rotulo nenhum a mais.

    Por que a escala? Cosseno fica entre -1 e 1; sem multiplicar, o softmax fica quase uniforme
    e o gradiente, fraco. 20 e o padrao do sentence-transformers (temperatura 0,05).
    """
    raise NotImplementedError("TODO 3: perda_contrastiva")


def lotes(pares: list[Par], tamanho: int, rng: random.Random) -> list[list[Par]]:
    """PRONTO. Embaralha e monta lotes sem dois pares com o mesmo positivo.

    Dois pares com o mesmo trecho no lote viram falso negativo: o positivo de um e tratado como
    negativo do outro, e a perda empurra a pergunta para longe da propria resposta.
    """
    restantes = pares[:]
    rng.shuffle(restantes)
    saida = []
    while restantes:
        lote, vistos, sobra = [], set(), []
        for p in restantes:
            if len(lote) < tamanho and p.positivo not in vistos:
                lote.append(p)
                vistos.add(p.positivo)
            else:
                sobra.append(p)
        saida.append(lote)
        restantes = sobra
    return saida


@dataclass
class Relatorio:
    perdas: list[float] = field(default_factory=list)  # media de cada epoca
    segundos: float = 0.0
    treinaveis: int = 0
    total: int = 0


def treinar(
    modelo, pares: list[Par], epocas: int = 3, lote: int = 16, taxa: float = 2e-5, semente: int = 0, aviso=print
) -> Relatorio:
    """PRONTO, usa o TODO 3. Treina so os parametros com requires_grad (com LoRA, so A e B).

    `modelo` e um SentenceTransformer, ou qualquer coisa com `.preprocess(textos)` e que, chamada
    com o resultado, devolva {"sentence_embedding": tensor}.
    """
    torch.manual_seed(semente)
    rng = random.Random(semente)
    parametros = [p for p in modelo.parameters() if p.requires_grad]
    rel = Relatorio(
        treinaveis=sum(p.numel() for p in parametros), total=sum(p.numel() for p in modelo.parameters())
    )
    otimizador = torch.optim.AdamW(parametros, lr=taxa)

    def codificar(textos: list[str]) -> torch.Tensor:
        return modelo(modelo.preprocess(textos))["sentence_embedding"]

    inicio = time.perf_counter()
    modelo.train()  # liga o dropout
    for epoca in range(1, epocas + 1):
        perdas = []
        for grupo in lotes(pares, lote, rng):
            perda = perda_contrastiva(
                codificar([p.consulta for p in grupo]),
                codificar([p.positivo for p in grupo]),
                codificar([p.negativo for p in grupo]),
            )
            otimizador.zero_grad()
            perda.backward()
            otimizador.step()
            perdas.append(perda.item())
        rel.perdas.append(sum(perdas) / len(perdas))
        aviso(f"  epoca {epoca}/{epocas}: perda {rel.perdas[-1]:.3f} ({time.perf_counter() - inicio:.0f}s)")
    modelo.eval()
    rel.segundos = time.perf_counter() - inicio
    return rel
