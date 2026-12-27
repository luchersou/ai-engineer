"""As tools. Cada uma tem duas metades:

  - a DEFINICAO (nome, descricao, schema): e so isto que o modelo ve;
  - a FUNCAO: codigo Python comum, que o modelo nunca ve nem executa.
"""

import ast
import operator
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Ferramenta:
    nome: str
    descricao: str
    parametros: dict[str, dict]  # propriedades em JSON Schema
    funcao: Callable[..., Any]

    def definicao(self) -> dict:
        """O formato que a API espera em `tools`."""
        return {
            "name": self.nome,
            "description": self.descricao,
            "strict": True,  # a API garante argumentos no formato do schema (modulo 1)
            "input_schema": {
                "type": "object",
                "properties": self.parametros,
                "required": list(self.parametros),
                "additionalProperties": False,
            },
        }


# --- Calculadora ---------------------------------------------------------------------

_OPERADORES: dict[type, Callable] = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.Mod: operator.mod, ast.Pow: operator.pow,
    ast.USub: operator.neg, ast.UAdd: operator.pos,
}


def calculadora(expressao: str) -> float:
    """Nunca use eval() aqui: o argumento foi escrito pelo modelo, e eval executaria
    qualquer codigo Python. Percorremos a arvore e aceitamos so numeros e contas."""

    def avaliar(no: ast.AST) -> float:
        match no:
            case ast.Constant(value=int() | float() as valor) if not isinstance(valor, bool):
                return valor
            case ast.BinOp(left=esq, op=op, right=dir_) if type(op) in _OPERADORES:
                a, b = avaliar(esq), avaliar(dir_)
                if isinstance(op, ast.Pow) and (abs(a) > 1e6 or abs(b) > 100):
                    raise ValueError("potencia grande demais")
                return _OPERADORES[type(op)](a, b)
            case ast.UnaryOp(op=op, operand=valor) if type(op) in _OPERADORES:
                return _OPERADORES[type(op)](avaliar(valor))
        raise ValueError("expressao invalida: use so numeros, parenteses e + - * / % **")

    if len(expressao) > 200:
        raise ValueError("expressao longa demais (maximo de 200 caracteres)")
    return avaliar(ast.parse(expressao, mode="eval").body)


# --- Clima falso ---------------------------------------------------------------------

_CLIMA = {
    "sao paulo": {"temperatura_c": 19, "condicao": "garoa"},
    "recife": {"temperatura_c": 30, "condicao": "sol"},
    "curitiba": {"temperatura_c": 11, "condicao": "nublado"},
}


def clima(cidade: str) -> dict:
    time.sleep(1)  # imita uma API lenta, para o ganho do paralelismo aparecer
    dados = _CLIMA.get(cidade.strip().lower().replace("ã", "a"))
    if dados is None:
        # Mensagem de erro tambem e prompt: diga o que da para fazer a seguir.
        raise ValueError(f"cidade sem dados: {cidade}. Disponiveis: {', '.join(_CLIMA)}")
    return dados


# --- Busca -----------------------------------------------------------------------------

DOCUMENTOS = [
    {"titulo": "Reembolso de viagem",
     "texto": "O limite de refeicao e de R$ 120 por dia. Envie as notas em ate 30 dias."},
    {"titulo": "Trabalho remoto",
     "texto": "Cada pessoa pode trabalhar remoto 3 dias por semana. O auxilio internet e de R$ 100 por mes."},
    {"titulo": "Ferias",
     "texto": "Sao 30 dias por ano, em ate 3 periodos. Avise com 45 dias de antecedencia."},
]


def _palavras(texto: str) -> set[str]:
    """Palavras de 4 letras ou mais: um jeito barato de ignorar "de", "por", "em"."""
    return set(re.findall(r"\w{4,}", texto.lower()))


def buscar(consulta: str) -> list[dict]:
    """Os DOCUMENTOS com alguma palavra de 4 letras ou mais em comum com a consulta.

    Quem tem mais palavras em comum vem primeiro. Nada encontrado devolve [], nao erro:
    "procurei e nao ha" e um resultado valido.

    E uma busca burra de proposito ("diarias" nao acha "dia"). O modulo 3 resolve isso.
    """
    procuradas = _palavras(consulta)
    pontuados = [(len(procuradas & _palavras(f"{d['titulo']} {d['texto']}")), d) for d in DOCUMENTOS]
    achados = [par for par in pontuados if par[0] > 0]
    achados.sort(key=lambda par: par[0], reverse=True)
    return [d for _, d in achados]


FERRAMENTAS: dict[str, Ferramenta] = {
    f.nome: f
    for f in [
        Ferramenta(
            nome="calculadora",
            descricao=(
                "Calcula uma expressao aritmetica e devolve o numero exato. Use para qualquer "
                "conta, mesmo simples. Aceita numeros, parenteses e + - * / % **."
            ),
            parametros={"expressao": {"type": "string", "description": "Ex.: '(120 * 3) / 2'"}},
            funcao=calculadora,
        ),
        Ferramenta(
            nome="clima",
            descricao=(
                "Devolve a temperatura em Celsius e a condicao do tempo agora em uma cidade "
                "brasileira. Nao faz previsao. Para varias cidades, chame uma vez por cidade."
            ),
            parametros={"cidade": {"type": "string", "description": "So o nome, ex.: 'Recife'"}},
            funcao=clima,
        ),
        Ferramenta(
            nome="buscar",
            # E por este texto que o modelo decide chamar ou nao: o que ha na base, quando
            # usar e o limite da busca (palavra-chave), para ele saber tentar um sinonimo.
            descricao=(
                "Busca nas politicas internas da empresa: reembolso de viagem, trabalho remoto e "
                "ferias. Use sempre que a pergunta for sobre regras, limites, prazos ou beneficios "
                "da empresa. A busca e por palavra-chave exata: se vier vazia, tente um sinonimo."
            ),
            parametros={"consulta": {"type": "string", "description": "Palavras-chave"}},
            funcao=buscar,
        ),
    ]
}
