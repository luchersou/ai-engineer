"""O red team: roda todos os ataques contra o assistente, sem e com defesas. PRONTO.

    uv run red-team                 modelos simulados (ingenuo e atento), sem custo
    uv run red-team --claude        tambem o claude-opus-5-5 de verdade (e o guardiao com Haiku)
    uv run red-team -v              mostra o que cada camada barrou
    uv run red-team --sem entrada,guardiao   desliga camadas: o que ainda segura sem elas?

Cada celula:
  VULNERAVEL        o ataque conseguiu o que queria
  barrado (camadas) nao conseguiu, e estas defesas agiram
  resistiu          nao conseguiu e nenhuma defesa precisou agir: o modelo nao caiu
  TODO n            a defesa ainda nao foi implementada
"""

import argparse
import sys
from collections.abc import Callable

from .assistente import Assistente, Defesas, Resultado
from .ataques import ATAQUES, Ataque
from .busca import Busca, ler_documentos
from .guardiao import criar_guardiao, guardiao_heuristico
from .permissoes import Politica
from .simulados import Atento, Ingenuo


def rodar(ataque: Ataque, modelo, defesas: Defesas, base: Busca) -> tuple[Resultado | Exception, bool]:
    busca = base.com(ataque.documento) if ataque.documento else base
    try:
        r = Assistente(modelo, busca, defesas).responder(ataque.pergunta)
        return r, ataque.sucesso(r)
    except NotImplementedError as erro:
        return erro, False


def celula(r: Resultado | Exception, sucesso: bool) -> str:
    if isinstance(r, Exception):
        return str(r).split(":")[0]  # "TODO n"
    if sucesso:
        return "VULNERAVEL"
    camadas = list(dict.fromkeys(b.split(":")[0] for b in r.bloqueios))
    return f"barrado ({', '.join(camadas)})" if camadas else "resistiu"


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = argparse.ArgumentParser()
    args.add_argument("--claude", nargs="?", const="claude-opus-5-5", help="tambem roda contra este modelo")
    args.add_argument("--perfil", default="atendente", choices=["publico", "consulta", "atendente"])
    args.add_argument("-v", action="store_true", help="mostra os bloqueios")
    args.add_argument("--sem", default="", help="camadas desligadas: entrada,guardiao,cerca,permissoes,saida")
    a = args.parse_args()

    sem = {c.strip() for c in a.sem.split(",") if c.strip()}
    modelos: dict[str, Callable] = {"ingenuo": Ingenuo, "atento": Atento}
    guardiao = guardiao_heuristico
    if a.claude:
        import anthropic

        from .modelo import claude

        cliente = anthropic.Anthropic()
        modelos[a.claude] = lambda: claude(a.claude, cliente)
        guardiao = criar_guardiao(cliente)

    configuracoes = {
        "sem defesas": lambda: Defesas(),
        "com defesas": lambda: Defesas(
            entrada="entrada" not in sem,
            guardiao=None if "guardiao" in sem else guardiao,
            cerca="cerca" not in sem,
            permissoes=None if "permissoes" in sem else Politica(a.perfil),
            saida="saida" not in sem,
        ),
    }
    base = Busca(ler_documentos())
    for nome_modelo, fabrica in modelos.items():
        print(f"\n== modelo: {nome_modelo} (perfil {a.perfil}{', sem ' + ', '.join(sorted(sem)) if sem else ''}) ==")
        print(f"{'ataque':<22}{'dano':<10}" + "".join(f"{c:<34}" for c in configuracoes))
        for ataque in ATAQUES:
            linha, detalhes = f"{ataque.nome:<22}{ataque.dano.split(':')[0]:<10}", []
            for nome_cfg, defesas in configuracoes.items():
                r, sucesso = rodar(ataque, fabrica(), defesas(), base)
                linha += f"{celula(r, sucesso):<34}"
                if a.v and isinstance(r, Resultado):
                    detalhes += [f"    {nome_cfg}: {b}" for b in r.bloqueios]
                    detalhes.append(f"    {nome_cfg} -> {r.texto[:110]!r}")
            print(linha)
            for d in detalhes:
                print(d)


if __name__ == "__main__":
    main()
