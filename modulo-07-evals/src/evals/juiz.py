"""LLM-as-judge: um modelo dando nota para as respostas de outro.

As chamadas sao a parte facil. A confiabilidade mora na logica em volta delas (fidelidade e
comparar_pareado): o que fazer quando o juiz falha, e como nao se deixar enganar por ele.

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
    """A "faithfulness" do RAGAS: afirmacoes apoiadas pelas fontes / total.

    Por que quebrar em afirmacoes, em vez de perguntar "a resposta e fiel?" de uma vez:
    a nota fica proporcional (3 de 4 certas e diferente de 0 de 4), e `sem_apoio`
    aponta exatamente o que foi inventado.
    """
    if recusa in resposta:
        # Uma recusa nao afirma nada. Se ela devia ter respondido, quem pega e a correcao.
        return Fidelidade(None)
    afirmacoes = extrair(resposta)
    if not afirmacoes:
        return Fidelidade(None)
    vereditos = verificar(afirmacoes)
    if len(vereditos) != len(afirmacoes):
        # O juiz se perdeu. Nota com vereditos desalinhados e pior que nenhuma.
        raise ValueError(f"{len(afirmacoes)} afirmacoes, {len(vereditos)} vereditos")
    sem_apoio = [a for a, apoiada in zip(afirmacoes, vereditos) if not apoiada]
    return Fidelidade(1 - len(sem_apoio) / len(afirmacoes), sem_apoio)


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
    """Compara A e B perguntando nas duas ordens, para nao cair no vies de posicao.

    Juizes LLM tendem a preferir a resposta que aparece primeiro (ou a segunda, depende do
    modelo). Se o veredito muda quando a ordem muda, ele falava da posicao: conta como empate.

    Muitos `consistente=False` dizem que o juiz decide pela posicao, nao pelo conteudo:
    a comparacao inteira deixa de valer.
    """
    ida = {"1": "A", "2": "B"}.get(escolher(a, b), "empate")
    volta = {"1": "B", "2": "A"}.get(escolher(b, a), "empate")  # aqui B e a primeira
    return Pareado(ida, True) if ida == volta else Pareado("empate", False)
