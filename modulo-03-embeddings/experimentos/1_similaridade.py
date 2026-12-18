"""Compara frases com as tres medidas. Precisa do TODO 1.

Uso: uv run python experimentos/1_similaridade.py
"""

import numpy as np

from busca.embedders import EmbedderLocal
from busca.similaridade import cosseno, distancia_euclidiana, produto_escalar

BASE = "Quero cancelar minha assinatura"
OUTRAS = [
    "Como faço para encerrar meu plano?",     # mesmo sentido, outras palavras
    "I want to cancel my subscription",       # mesmo sentido, outro idioma
    "Não quero cancelar minha assinatura",    # sentido oposto, quase as mesmas palavras
    "Quero renovar minha assinatura",
    "O jogo foi adiado por causa da chuva",   # nada a ver
]

embedder = EmbedderLocal()
base = embedder.consulta(BASE)
print(f"vetor de {len(base)} numeros, comeca com {np.round(base[:5], 3)}\n")
print(f"{'cosseno':>8} {'escalar':>8} {'euclid.':>8}  comparado com: {BASE!r}")
for texto, v in zip(OUTRAS, embedder.documentos(OUTRAS)):
    print(f"{cosseno(base, v):8.3f} {produto_escalar(base, v):8.3f} "
          f"{distancia_euclidiana(base, v):8.3f}  {texto}")

print("\nO mesmo vetor, 3x maior (direcao igual, tamanho diferente):")
print(f"{cosseno(base, base * 3):8.3f} {produto_escalar(base, base * 3):8.3f} "
      f"{distancia_euclidiana(base, base * 3):8.3f}")
