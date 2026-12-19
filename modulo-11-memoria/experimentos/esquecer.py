"""Janela x resumo: o que o chatbot ainda sabe no fim de uma conversa longa. Usa a API (centavos).

    uv run python experimentos/esquecer.py
    uv run python experimentos/esquecer.py claude-opus-5-5

Sem memoria de longo prazo, de proposito: aqui so importa a de curto prazo. O nome e a data
aparecem no 1o turno; depois vem conversa comprida; no fim, a pergunta que depende do 1o turno.
"""

import sys

from chatbot import llm
from chatbot.contexto import montar
from chatbot.curto import compactar, janela
from chatbot.custo import custo
from chatbot.extracao import criar_resumidor
from chatbot.sessoes import Turno

PRIMEIRA = "Oi, sou a Marina, da filial de Recife. Meu notebook vence a troca em marco e quero me planejar."
ENCHIMENTO = [
    "Como funciona a cota de impressao? Explique com detalhes e exemplos.",
    "E se eu precisar imprimir colorido para uma apresentacao grande?",
    "Me explique como mandar um arquivo de 40 MB para um fornecedor.",
    "Por quanto tempo da para recuperar um arquivo apagado do repositorio? Como pedir?",
    "Quais sao as equipes de tecnologia e onde cada uma fica?",
    "Quando devo usar a VPN? Vale para o wifi do hotel?",
]
ULTIMA = "Voltando ao comeco: qual e o meu nome, minha filial, e quando troco o notebook?"

ORCAMENTO = 600  # tokens estimados de historico que cabem; baixo para forcar o esquecimento


def conversar(cliente, modelo: str, estrategia: str) -> tuple[str, float]:
    resumir = criar_resumidor(cliente)
    turnos, resumo, total = [], "", 0.0
    for pergunta in [PRIMEIRA, *ENCHIMENTO, ULTIMA]:
        if estrategia == "janela":
            turnos = janela(turnos, ORCAMENTO)
        else:
            resumo, turnos = compactar(turnos, resumo, ORCAMENTO, ORCAMENTO // 3, resumir)
        req, nova = montar(resumo, turnos, "", pergunta)
        r = llm.chamar(cliente, modelo, **req)
        total += custo(modelo, r.usage) or 0.0
        turnos.append(Turno(nova, {"role": "assistant", "content": llm.texto_de(r)}))
    return turnos[-1].assistente["content"], total


def main(cliente=None, modelo: str | None = None) -> None:
    import anthropic

    cliente = cliente or anthropic.Anthropic()
    modelo = modelo or (sys.argv[1] if len(sys.argv) > 1 else llm.MODELO_BARATO)
    for estrategia in ("janela", "resumo"):
        resposta, dolares = conversar(cliente, modelo, estrategia)
        print(f"--- {estrategia} (US$ {dolares:.4f} na conversa, sem contar o resumidor)\n{resposta}\n")


if __name__ == "__main__":
    main()
