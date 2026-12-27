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
    """A lista de problemas. Lista vazia: pode passar.

    Os dois dicionarios sao {config: {metrica: valor}}. Quem manda e o BASELINE: melhorar nao
    e problema, e config ou metrica nova tambem nao. Mas algo que SUMIU e: sem isto, apagar
    uma metrica seria um jeito de deixar o CI verde.

    Por que uma tolerancia: com poucas perguntas, uma a mais ou a menos mexe muito na media.
    Sem folga, o CI fica vermelho por ruido e as pessoas aprendem a ignora-lo.
    """
    problemas = []
    for config, metricas in baseline.items():
        if config not in atual:
            problemas.append(f"{config}: nao rodou")
            continue
        for metrica, antes in metricas.items():
            agora = atual[config].get(metrica)
            if agora is None:
                problemas.append(f"{config} {metrica}: sumiu")
            elif agora < antes - tolerancia:
                problemas.append(f"{config} {metrica}: {antes:.2f} -> {agora:.2f}")
    return problemas


def ler_baseline(caminho: Path = BASELINE) -> dict | None:
    return json.loads(caminho.read_text(encoding="utf-8")) if caminho.exists() else None


def salvar_baseline(geral: dict[str, dict], caminho: Path = BASELINE) -> None:
    so_ci = {cfg: {m: round(v[m], 4) for m in METRICAS_CI if m in v} for cfg, v in geral.items()}
    caminho.write_text(json.dumps(so_ci, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
