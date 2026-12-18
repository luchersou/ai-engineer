"""Portao do CI: as metricas de busca nao podem piorar sem ninguem ver."""

import json
from pathlib import Path

from .golden import DADOS

BASELINE = DADOS / "baseline.json"

# Metricas em que mais e melhor. "caracteres" fica de fora: menos contexto pode ser bom ou ruim.
METRICAS_CI = ("recall@4", "completo", "mrr", "ndcg@4", "abstencao")


def verificar_regressao(
    atual: dict[str, dict[str, float]],
    baseline: dict[str, dict[str, float]],
    tolerancia: float = 0.02,
) -> list[str]:
    """TODO 6: devolva a lista de problemas. Lista vazia: pode passar.

    Os dois dicionarios sao {config: {metrica: valor}}, por exemplo
    {"modulo5": {"recall@4": 0.81, "mrr": 0.77}}. Para cada config e metrica do BASELINE:

      - config ausente em `atual`:   "modulo5: nao rodou"
      - metrica ausente:             "modulo5 mrr: sumiu"
      - atual < baseline - tolerancia: "modulo5 mrr: 0.77 -> 0.70"   (duas casas)

    Melhorar nao e problema. Config ou metrica nova, que o baseline nao tem, tambem nao.

    Por que uma tolerancia: com poucas perguntas, uma a mais ou a menos mexe muito na media.
    Sem folga, o CI fica vermelho por ruido e as pessoas aprendem a ignora-lo.
    """
    raise NotImplementedError("TODO 6: verificar_regressao")


def ler_baseline(caminho: Path = BASELINE) -> dict | None:
    return json.loads(caminho.read_text(encoding="utf-8")) if caminho.exists() else None


def salvar_baseline(geral: dict[str, dict], caminho: Path = BASELINE) -> None:
    so_ci = {cfg: {m: round(v[m], 4) for m in METRICAS_CI if m in v} for cfg, v in geral.items()}
    caminho.write_text(json.dumps(so_ci, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
