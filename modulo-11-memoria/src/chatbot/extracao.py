"""Trabalho de bastidor: extrair o que vale lembrar e resumir o que saiu da janela. PRONTO.

Os dois usam o modelo barato e um prompt proprio. Nao tentam aproveitar o cache da conversa:
o prefixo e outro (outro modelo, outro system), entao nao haveria o que reaproveitar.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass, field

from .llm import MODELO_BARATO, texto_de
from .sessoes import Turno

# Chaves fechadas: sem isso o modelo inventa "cidade", "local", "filial_atual" para a mesma coisa,
# e o perfil vira uma bagunca de sinonimos.
CHAVES_PERFIL = ["nome", "cargo", "filial", "equipe", "estilo_de_resposta"]

SCHEMA = {
    "type": "object",
    "properties": {
        "perfil": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"chave": {"type": "string", "enum": CHAVES_PERFIL}, "valor": {"type": "string"}},
                "required": ["chave", "valor"],
                "additionalProperties": False,
            },
        },
        "lembrancas": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["perfil", "lembrancas"],
    "additionalProperties": False,
}

PROMPT_EXTRAIR = f"""Voce cuida da memoria de longo prazo de um assistente interno da Rota Norte Logistica.
Leia a troca abaixo e devolva so o que vale lembrar SOBRE A PESSOA em conversas futuras:

- perfil: dados estaveis dela. Chaves possiveis: {", ".join(CHAVES_PERFIL)}.
- lembrancas: fatos, preferencias, planos ou problemas dela que continuam valendo depois desta
  conversa. Uma frase curta e autossuficiente cada, em terceira pessoa ("Prefere respostas em topicos").

NAO guarde: o que o assistente disse, conhecimento geral da empresa, cumprimentos, a pergunta em si,
nem nada que a pessoa pediu para esquecer. Na duvida, nao guarde. Listas vazias sao a resposta comum."""


@dataclass
class Extraido:
    perfil: dict[str, str] = field(default_factory=dict)
    lembrancas: list[str] = field(default_factory=list)


def criar_extrator(cliente) -> Callable[[str, str], Extraido]:
    def extrair(pergunta: str, resposta: str) -> Extraido:
        r = cliente.messages.create(
            model=MODELO_BARATO,
            max_tokens=2000,
            system=PROMPT_EXTRAIR,
            messages=[{"role": "user", "content": f"<pessoa>{pergunta}</pessoa>\n<assistente>{resposta}</assistente>"}],
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
        )
        if r.stop_reason != "end_turn":
            return Extraido()  # sem memoria nova e melhor que memoria quebrada
        dados = json.loads(texto_de(r))
        return Extraido({p["chave"]: p["valor"] for p in dados["perfil"]}, dados["lembrancas"])

    return extrair


PROMPT_RESUMIR = """Voce resume conversas antigas de um assistente interno, para o proprio assistente
continuar a conversa sem o historico completo. Junte o resumo anterior (se houver) com os turnos novos.
Mantenha: o que a pessoa quer, decisoes tomadas, numeros, nomes e pendencias. Corte: cumprimentos,
repeticoes e explicacoes que ja foram dadas. Escreva em topicos, no maximo 200 palavras."""


def _texto(mensagem: dict) -> str:
    conteudo = mensagem["content"]
    return conteudo if isinstance(conteudo, str) else "\n".join(b.get("text", "") for b in conteudo)


def criar_resumidor(cliente) -> Callable[[str, list[Turno]], str]:
    def resumir(resumo_anterior: str, turnos: list[Turno]) -> str:
        conversa = "\n\n".join(f"Pessoa: {_texto(t.usuario)}\nAssistente: {_texto(t.assistente)}" for t in turnos)
        r = cliente.messages.create(
            model=MODELO_BARATO,
            max_tokens=2000,
            system=PROMPT_RESUMIR,
            messages=[{
                "role": "user",
                "content": f"<resumo_anterior>{resumo_anterior or '(nenhum)'}</resumo_anterior>\n"
                           f"<turnos>\n{conversa}\n</turnos>",
            }],
            output_config={"effort": "low"},
        )
        return texto_de(r).strip()

    return resumir
