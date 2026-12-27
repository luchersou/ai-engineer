"""O mesmo chat, montado de tres jeitos, e quanto cada um le do cache. Usa a API (centavos).

    uv run python experimentos/cache.py                       # Haiku 5.5, o mais barato
    uv run python experimentos/cache.py claude-opus-5-5

  certa       a do contexto.py: system fixo, historico guardado como foi enviado, memoria no fim.
  deslizante  igual, mas so os 2 ultimos turnos: o comeco da conversa muda a cada pergunta.
  errada      perfil e horario no system: o prefixo muda em TODA requisicao.

Rode duas vezes seguidas: na segunda, ate o 1o turno le o system do cache (TTL de 5 min).
"""

import sys
from datetime import datetime

from chatbot import llm
from chatbot.contexto import SYSTEM_FIXO, formatar_memoria, montar
from chatbot.custo import custo
from chatbot.sessoes import Turno
from chatbot.tokens import estimar

PERFIL = {"nome": "Marina", "filial": "Recife", "equipe": "Sentinela"}
PERGUNTAS = [
    "Oi! Minha VPN caiu de novo, o que eu faco?",
    "E se cair no meio de uma reuniao?",
    "Qual o ramal do suporte mesmo?",
    "Funciona no sabado?",
    "E para chamado que para a operacao?",
]


def requisicao(variante: str, turnos: list[Turno], pergunta: str) -> tuple[dict, dict]:
    memoria = formatar_memoria(PERFIL, [])
    if variante == "certa":
        return montar("", turnos, memoria, pergunta)
    if variante == "deslizante":
        return montar("", turnos[-2:], memoria, pergunta)
    # errada: o dado que muda vem ANTES do texto fixo
    req, nova = montar("", turnos, "", pergunta)
    sistema = f"Perfil: {PERFIL}\nAgora: {datetime.now():%H:%M:%S.%f}\n\n{SYSTEM_FIXO}"
    req["system"] = [{"type": "text", "text": sistema, "cache_control": {"type": "ephemeral"}}]
    return req, nova


def rodar(cliente, modelo: str, variante: str) -> list:
    turnos, usos = [], []
    for pergunta in PERGUNTAS:
        req, nova = requisicao(variante, turnos, pergunta)
        r = llm.chamar(cliente, modelo, **req)
        turnos.append(Turno(nova, {"role": "assistant", "content": llm.texto_de(r)}))
        usos.append(r.usage)
    return usos


def main(cliente=None, modelo: str | None = None) -> None:
    import anthropic

    cliente = cliente or anthropic.Anthropic()
    modelo = modelo or (sys.argv[1] if len(sys.argv) > 1 else llm.MODELO_BARATO)

    exato = cliente.messages.count_tokens(model=modelo, system=SYSTEM_FIXO, messages=[{"role": "user", "content": "oi"}])
    print(f"system fixo: {exato.input_tokens} tokens (exato, com 'oi') x {estimar(SYSTEM_FIXO)} (estimado)")
    print("abaixo de 512 tokens, o cache_control e ignorado sem aviso\n")

    for variante in ("certa", "deslizante", "errada"):
        print(f"--- {variante}")
        print(f"{'turno':>5} {'lidos':>7} {'escritos':>8} {'sem cache':>9} {'US$':>9}")
        total = 0.0
        for i, u in enumerate(rodar(cliente, modelo, variante), 1):
            dolares = custo(modelo, u) or 0.0
            total += dolares
            print(f"{i:>5} {u.cache_read_input_tokens or 0:>7} {u.cache_creation_input_tokens or 0:>8} {u.input_tokens:>9} {dolares:>9.5f}")
        print(f"{'':>32} {total:>9.5f}\n")


if __name__ == "__main__":
    main()
