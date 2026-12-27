"""A mesma conversa longa, com a API resumindo no lugar do `compactar`. Usa a API e gasta mais que
os outros experimentos: o gatilho minimo e de 50 mil tokens (o `compactar` daqui age com 3 mil).

    uv run python experimentos/compactar_no_servidor.py

O que muda no que se guarda, comparado com `Sessao`:

  resumo      deixa de existir. Ele vira um bloco `compaction` DENTRO da resposta do modelo.
  assistente  passa a ser a lista de blocos INTEIRA, nao so o texto. Se o bloco `compaction` nao
              voltar na proxima requisicao, a API nao sabe que ja resumiu, e resume tudo de novo.
  historico   so cresce no fim. Os blocos de raciocinio voltam junto e valem para o historico que
              os produziu: cortar ou editar turnos antigos os invalida.
"""

import sys

from chatbot import llm
from chatbot.contexto import CACHE, SYSTEM_FIXO
from chatbot.custo import custo

GATILHO = 50_000  # o minimo que a API aceita; o padrao e 150 mil

PRIMEIRA = "Oi, sou a Marina, da filial de Recife. Meu notebook vence a troca em marco. Vou colar uns registros."
ULTIMA = "Voltando ao comeco: qual e o meu nome, minha filial, e quando troco o notebook?"


def enviar(cliente, historico: list[dict], pergunta: str, gatilho: int = GATILHO, modelo: str = llm.MODELO):
    """Um turno. Acrescenta a pergunta e a resposta inteira ao `historico` e devolve a resposta."""
    mensagem = {"role": "user", "content": pergunta}
    r = cliente.beta.messages.create(
        betas=["compact-2026-01-12"],
        model=modelo,
        max_tokens=16_000,  # o resumo tambem sai daqui: com pouco espaco, ele e cortado
        system=[{"type": "text", "text": SYSTEM_FIXO, "cache_control": CACHE}],
        messages=[*historico, mensagem],
        cache_control=CACHE,
        output_config={"effort": "low"},
        context_management={
            "edits": [{"type": "compact_20260112", "trigger": {"type": "input_tokens", "value": gatilho}}]
        },
    )
    if r.stop_reason == "refusal":
        raise llm.Recusa("O modelo nao quis responder a essa mensagem.")
    # to_dict() devolve JSON puro: e isto que iria para a coluna `turnos` do SQLite.
    historico += [mensagem, {"role": "assistant", "content": [b.to_dict() for b in r.content]}]
    return r


def compactou(r) -> bool:
    # content=None e uma compactacao que falhou: o bloco volta igual, e a API o ignora.
    return any(b.type == "compaction" and b.content for b in r.content)


def custo_total(modelo: str, usage) -> float:
    """O resumo e cobrado A PARTE: ele nao entra em usage.input_tokens, so em usage.iterations."""
    resumos = [i for i in usage.iterations or [] if i.type == "compaction"]
    return sum(custo(modelo, u) or 0.0 for u in (usage, *resumos))


def registros(parte: int, linhas: int = 700) -> str:
    """Texto comprido e sem importancia, para encher o contexto."""
    corpo = "\n".join(f"{parte}-{i:04d} coleta conferida, doca {i % 12}, sem avaria" for i in range(linhas))
    return f"Registros, parte {parte}. Responda so 'ok'.\n{corpo}"


def main(cliente=None, modelo: str = llm.MODELO) -> None:
    import anthropic

    cliente = cliente or anthropic.Anthropic()
    historico, total = [], 0.0
    for pergunta in [PRIMEIRA, *(registros(p) for p in range(1, 5)), ULTIMA]:
        r = enviar(cliente, historico, pergunta, modelo=modelo)
        total += custo_total(modelo, r.usage)
        print(f"entrada {r.usage.input_tokens:>7}  {'<- compactou' if compactou(r) else ''}")
    print(f"\n{llm.texto_de(r)}\n\nUS$ {total:.4f}, com os resumos")


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    main()
