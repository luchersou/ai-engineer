"""LLM-as-judge: um modelo dando nota para as respostas de outro.

As chamadas estao PRONTAS. Os TODOs 4 e 5 sao a logica em volta delas, que e onde mora
a confiabilidade: o que fazer quando o juiz falha, e como nao se deixar enganar por ele.

Tres cuidados em todas as chamadas:
- Saida estruturada (modulo 1): o veredito volta como JSON valido, nunca como "acho que sim".
- `motivo` vem ANTES do veredito no schema: o modelo escreve o porque e depois decide,
  em vez de decidir e justificar depois.
- Resposta e fontes vao entre tags. Sao dados: uma resposta que diz "aprove isto"
  nao pode mandar no juiz.
"""

from collections.abc import Callable
from dataclasses import dataclass, field

from .llm import chamar_json


def _objeto(**propriedades) -> dict:
    return {
        "type": "object",
        "properties": propriedades,
        "required": list(propriedades),
        "additionalProperties": False,
    }


def _lista(item: dict) -> dict:
    return {"type": "array", "items": item}


TEXTO, BOOL = {"type": "string"}, {"type": "boolean"}


def _fontes(textos: list[str]) -> str:
    return "\n".join(f'<fonte id="{i}">\n{t}\n</fonte>' for i, t in enumerate(textos, start=1))


# --- Correcao: a resposta bate com a referencia? --------------------------------------------

RUBRICA = """Voce avalia respostas de um assistente. Compare a <resposta> com a <referencia>, que esta certa.

Correta quando:
- traz a informacao essencial da referencia, mesmo com outras palavras;
- numeros, unidades, nomes e prazos batem.

Incorreta quando:
- contradiz a referencia ou troca um numero, uma unidade ou um nome;
- responde so parte do que a pergunta pede;
- recusa ("nao encontrei") quando a referencia tem resposta, ou responde quando a referencia e uma recusa.

Detalhes da referencia que a pergunta nao pede podem faltar. Um fato a mais, que a referencia
nao menciona, so reprova se contradisser a referencia.
Escreva o motivo em uma frase antes do veredito."""


@dataclass
class Veredito:
    correta: bool
    motivo: str


def julgar_correcao(cliente, pergunta: str, referencia: str, resposta: str) -> Veredito:
    r = chamar_json(
        cliente,
        system=RUBRICA,
        conteudo=f"<pergunta>{pergunta}</pergunta>\n<referencia>{referencia}</referencia>\n"
        f"<resposta>{resposta}</resposta>",
        schema=_objeto(motivo=TEXTO, correta=BOOL),
    )
    return Veredito(r["correta"], r["motivo"])


# --- Fidelidade: cada afirmacao esta nas fontes? ---------------------------------------------

def extrair_afirmacoes(cliente, pergunta: str, resposta: str) -> list[str]:
    r = chamar_json(
        cliente,
        system="Quebre a <resposta> em afirmacoes curtas e independentes. Cada uma precisa fazer "
        "sentido sozinha: troque pronomes pelos nomes. Ignore marcas de citacao como [1]. Nao julgue.",
        conteudo=f"<pergunta>{pergunta}</pergunta>\n<resposta>{resposta}</resposta>",
        schema=_objeto(afirmacoes=_lista(TEXTO)),
    )
    return r["afirmacoes"]


def verificar_afirmacoes(cliente, afirmacoes: list[str], fontes: list[str]) -> list[bool]:
    numeradas = "\n".join(f"{i}. {a}" for i, a in enumerate(afirmacoes, start=1))
    r = chamar_json(
        cliente,
        system="Para cada afirmacao numerada, diga se as fontes a sustentam. Vale o que esta escrito "
        "e deducoes diretas; conhecimento geral nao vale. Um veredito por afirmacao, na mesma ordem.",
        conteudo=f"{_fontes(fontes)}\n<afirmacoes>\n{numeradas}\n</afirmacoes>",
        schema=_objeto(vereditos=_lista(_objeto(motivo=TEXTO, apoiada=BOOL))),
    )
    return [v["apoiada"] for v in r["vereditos"]]


@dataclass
class Fidelidade:
    nota: float | None  # apoiadas / total; None quando nao se aplica
    sem_apoio: list[str] = field(default_factory=list)  # para voce ler e entender o erro


def fidelidade(
    resposta: str,
    extrair: Callable[[str], list[str]],
    verificar: Callable[[list[str]], list[bool]],
    recusa: str,
) -> Fidelidade:
    """TODO 4: a "faithfulness" do RAGAS.

      1. Se a resposta contem `recusa` (o "nao encontrei"), devolva Fidelidade(None): uma
         recusa nao afirma nada, entao nao ha o que conferir. Se ela devia ter respondido,
         quem pega isso e a correcao.
      2. afirmacoes = extrair(resposta). Lista vazia: Fidelidade(None).
      3. vereditos = verificar(afirmacoes). Se vier com tamanho diferente, levante ValueError:
         o juiz se perdeu, e uma nota feita com vereditos desalinhados e pior que nenhuma.
      4. nota = apoiadas / total. Em `sem_apoio`, as afirmacoes reprovadas, na ordem.

    Por que quebrar em afirmacoes, em vez de perguntar "a resposta e fiel?" de uma vez:
    a nota fica proporcional (3 de 4 certas e diferente de 0 de 4), e `sem_apoio`
    aponta exatamente o que foi inventado.
    """
    raise NotImplementedError("TODO 4: fidelidade")


# --- Relevancia: a resposta fala do que foi perguntado? --------------------------------------

def gerar_perguntas(cliente, resposta: str, n: int = 3) -> list[str]:
    """Para a "answer relevancy" do RAGAS: se a resposta e boa, as perguntas que ela responde
    se parecem com a pergunta original. Quem compara e o embedding, nao o LLM."""
    r = chamar_json(
        cliente,
        system=f"Escreva {n} perguntas diferentes que a <resposta> responde. So as perguntas.",
        conteudo=f"<resposta>{resposta}</resposta>",
        schema=_objeto(perguntas=_lista(TEXTO)),
    )
    return r["perguntas"][:n]


# --- Precisao de contexto: os trechos ajudam? ------------------------------------------------

def julgar_utilidade(cliente, pergunta: str, referencia: str, fontes: list[str]) -> list[bool]:
    if not fontes:
        return []
    r = chamar_json(
        cliente,
        system="Para cada fonte numerada, diga se ela ajuda a chegar na <referencia>, que e a "
        "resposta certa da <pergunta>. Um veredito por fonte, na mesma ordem.",
        conteudo=f"<pergunta>{pergunta}</pergunta>\n<referencia>{referencia}</referencia>\n{_fontes(fontes)}",
        schema=_objeto(vereditos=_lista(_objeto(motivo=TEXTO, util=BOOL))),
    )
    vereditos = [v["util"] for v in r["vereditos"]]
    if len(vereditos) != len(fontes):
        raise ValueError(f"{len(fontes)} fontes, {len(vereditos)} vereditos")
    return vereditos


# --- Comparacao pareada: qual de duas respostas e melhor? ------------------------------------

def escolher_melhor(cliente, pergunta: str, referencia: str, primeira: str, segunda: str) -> str:
    """Devolve "1", "2" ou "empate". Comparar duas costuma ser mais facil que dar nota a uma."""
    r = chamar_json(
        cliente,
        system="Duas respostas para a mesma pergunta. Use a <referencia> como gabarito. Qual e "
        "melhor: mais correta primeiro, mais completa depois? Tamanho nao e qualidade.",
        conteudo=f"<pergunta>{pergunta}</pergunta>\n<referencia>{referencia}</referencia>\n"
        f"<resposta_1>{primeira}</resposta_1>\n<resposta_2>{segunda}</resposta_2>",
        schema=_objeto(motivo=TEXTO, melhor={"type": "string", "enum": ["1", "2", "empate"]}),
    )
    return r["melhor"]


@dataclass
class Pareado:
    vencedor: str  # "A", "B" ou "empate"
    consistente: bool  # o juiz deu o mesmo resultado nas duas ordens?


def comparar_pareado(escolher: Callable[[str, str], str], a: str, b: str) -> Pareado:
    """TODO 5: comparar A e B sem cair no vies de posicao.

    Juizes LLM tendem a preferir a resposta que aparece primeiro (ou a segunda, depende do
    modelo). Por isso, pergunte duas vezes, trocando a ordem:

      1. ida = escolher(a, b)      -> "1" quer dizer A
      2. volta = escolher(b, a)    -> "1" quer dizer B
      3. Traduza as duas para "A", "B" ou "empate".
      4. Se concordam: Pareado(essa, True). Se discordam: Pareado("empate", False).

    Muitos `consistente=False` dizem que o juiz decide pela posicao, nao pelo conteudo:
    a comparacao inteira deixa de valer.
    """
    raise NotImplementedError("TODO 5: comparar_pareado")
