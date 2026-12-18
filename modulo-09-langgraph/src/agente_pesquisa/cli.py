"""Agente de pesquisa da Rota Norte, com aprovacao humana antes de agir.

A conversa fica gravada por --thread: rode de novo com a mesma thread e ela continua.
"""

import argparse
import json
import sys

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.types import Command

from .ferramentas import ESTADO, Sistema, criar_busca


SUBGRAFOS = {"pesquisador", "executor"}


def _curto(texto: str, n: int = 160) -> str:
    texto = " ".join(str(texto).split())
    return texto if len(texto) <= n else texto[:n] + "..."


def mostrar(caminho: tuple, atualizacao: dict) -> list:
    """Imprime cada passo e devolve os interrupts que aparecerem."""
    onde = caminho[-1].split(":")[0] if caminho else "agente"
    pendentes = []
    for no, mudanca in atualizacao.items():
        if no == "__interrupt__":
            pendentes += list(mudanca)
            continue
        if not caminho and no in SUBGRAFOS:
            continue  # o pai repete tudo o que o subgrafo fez; ja foi mostrado de dentro
        for m in (mudanca or {}).get("messages", []):
            if isinstance(m, AIMessage) and m.tool_calls:
                for p in m.tool_calls:
                    print(f"  [{onde}] pede {p['name']}({_curto(json.dumps(p['args'], ensure_ascii=False), 120)})",
                          file=sys.stderr)
            elif isinstance(m, ToolMessage):
                print(f"  [{onde}] {m.name} -> {_curto(m.content)}", file=sys.stderr)
            elif isinstance(m, HumanMessage) and m.name == "supervisor":
                print(f"  [supervisor -> {_curto(m.content, 200)}]", file=sys.stderr)
    return pendentes


def perguntar(pedido: dict) -> dict:
    print(f"\nACAO PROPOSTA: {pedido['tool']}")
    for campo, valor in pedido["args"].items():
        print(f"  {campo}: {valor}")
    while True:
        escolha = input("[a]provar, [e]ditar ou [r]ejeitar? ").strip().lower()[:1]
        if escolha == "a":
            return {"decisao": "aprovar"}
        if escolha == "r":
            return {"decisao": "rejeitar", "motivo": input("motivo: ").strip() or "sem motivo"}
        if escolha == "e":
            args = dict(pedido["args"])
            for campo, valor in args.items():
                novo = input(f"  {campo} [{valor}]: ").strip()
                if novo:
                    args[campo] = novo
            return {"decisao": "editar", "args": args}


def pendentes_salvos(grafo, config) -> list:
    """Interrupts esperando resposta nesta thread (o programa pode ter sido fechado no meio)."""
    snap = grafo.get_state(config, subgraphs=True)
    return list(snap.interrupts) + [i for t in snap.tasks for i in t.interrupts if i not in snap.interrupts]


def rodar(grafo, pergunta: str | None, thread: str) -> None:
    config = {"configurable": {"thread_id": thread}, "recursion_limit": 50}
    if salvos := pendentes_salvos(grafo, config):
        print("Esta thread parou esperando uma aprovacao. Continuando dela.", file=sys.stderr)
        entrada = Command(resume=perguntar(salvos[0].value))
    elif pergunta:
        entrada = {"messages": [HumanMessage(pergunta)]}
    else:
        sys.exit("faltou a pergunta")
    while True:
        pendentes = {}
        for caminho, atualizacao in grafo.stream(entrada, config, stream_mode="updates", subgraphs=True):
            for i in mostrar(caminho, atualizacao):
                pendentes[i.id] = i  # o mesmo interrupt aparece no subgrafo e no pai
        if not pendentes:
            break
        pedido = next(iter(pendentes.values()))  # um por vez: o no pede o proximo ao rodar de novo
        entrada = Command(resume=perguntar(pedido.value))
    final = grafo.get_state(config).values["messages"][-1]
    print(f"\n{final.content}\n")


def historico(grafo, thread: str) -> None:
    """Cada passo do grafo vira um checkpoint. Daqui da para voltar a qualquer um."""
    config = {"configurable": {"thread_id": thread}}
    for snap in reversed(list(grafo.get_state_history(config))):
        msgs = snap.values.get("messages", [])
        ultima = _curto(msgs[-1].content, 70) if msgs else ""
        print(f"passo {snap.metadata.get('step'):>3}  proximo={list(snap.next)!s:<28} {len(msgs):>3} msgs  {ultima}")


def main() -> None:
    sys.stdout.reconfigure(errors="replace")
    sys.stderr.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pergunta", nargs="?")
    parser.add_argument("--thread", default="padrao", help="conversa a continuar (padrao: 'padrao')")
    parser.add_argument("--modo", choices=["agente", "supervisor"], default="agente")
    parser.add_argument("--historico", action="store_true", help="mostra os checkpoints da thread")
    parser.add_argument("--acoes", action="store_true", help="mostra o que ja foi registrado no sistema falso")
    args = parser.parse_args()

    sistema = Sistema()
    if args.acoes:
        for a in sistema.listar():
            print(json.dumps(a, ensure_ascii=False))
        return

    from langgraph.checkpoint.sqlite import SqliteSaver

    from .montagem import criar_busca_real, criar_llm, montar

    ESTADO.mkdir(exist_ok=True)
    try:
        with SqliteSaver.from_conn_string(str(ESTADO / f"conversas-{args.modo}.sqlite")) as checkpointer:
            if args.historico:  # so le os checkpoints: nem modelo nem busca sao usados
                historico(montar(args.modo, criar_llm(), criar_busca(lambda c: []), sistema, checkpointer), args.thread)
                return
            grafo = montar(args.modo, criar_llm(), criar_busca_real(), sistema, checkpointer)
            rodar(grafo, args.pergunta, args.thread)
    except (EOFError, KeyboardInterrupt):
        print("\nparado. Rode de novo com a mesma --thread para continuar de onde parou.")
    except NotImplementedError as erro:
        sys.exit(f"Ainda falta implementar: {erro}")
    except TypeError as erro:
        if "authentication" not in str(erro):
            raise
        sys.exit("Sem credencial da Anthropic. Rode `ant auth login` ou defina ANTHROPIC_API_KEY.")


if __name__ == "__main__":
    main()
