"""Um turno do chatbot, do comeco ao fim. PRONTO.

  1. Busca a memoria de longo prazo: perfil + lembrancas parecidas com a pergunta.
  2. Compacta a conversa, se passou do limite (TODO 2).
  3. Monta a requisicao (TODOs 5 e 6) e chama o modelo.
  4. Guarda o turno EXATAMENTE como foi enviado.
  5. Extrai o que vale lembrar da troca e grava (TODO 3).

O passo 5 e sincrono aqui, por simplicidade: a pessoa espera a extracao antes de poder perguntar de
novo. Num produto, ele iria para uma fila e rodaria em segundo plano.
"""

from collections.abc import Callable
from dataclasses import dataclass, field

from . import llm
from .contexto import formatar_memoria, montar
from .curto import compactar
from .extracao import Extraido
from .longo import Memoria
from .sessoes import Sessao, Sessoes, Turno

# Em tokens estimados. Baixos de proposito, para ver a compactacao acontecer numa conversa curta.
LIMITE_CONVERSA = 3000  # passou disso, compacta
MANTER_RECENTES = 1000  # depois de compactar, os turnos recentes que ficam inteiros


@dataclass
class Resposta:
    texto: str
    usage: object
    lembrancas_usadas: list[str] = field(default_factory=list)
    compactou: bool = False
    aprendeu: list[str] = field(default_factory=list)  # o que foi gravado na memoria longa


class Chatbot:
    def __init__(
        self,
        cliente,
        memoria: Memoria,
        sessoes: Sessoes,
        extrair: Callable[[str, str], Extraido],
        resumir: Callable,
        modelo: str = llm.MODELO,
    ) -> None:
        self.cliente, self.memoria, self.sessoes = cliente, memoria, sessoes
        self.extrair, self.resumir, self.modelo = extrair, resumir, modelo

    def responder(self, sessao: Sessao, pergunta: str) -> Resposta:
        usuario = sessao.usuario
        perfil = self.memoria.perfil(usuario)
        lembrancas = self.memoria.recordar(usuario, pergunta)

        resumo, turnos = compactar(sessao.turnos, sessao.resumo, LIMITE_CONVERSA, MANTER_RECENTES, self.resumir)
        compactou = resumo != sessao.resumo
        sessao.resumo, sessao.turnos = resumo, turnos

        requisicao, mensagem = montar(sessao.resumo, sessao.turnos, formatar_memoria(perfil, lembrancas), pergunta)
        r = llm.chamar(self.cliente, self.modelo, **requisicao)
        texto = llm.texto_de(r)

        sessao.turnos = [*sessao.turnos, Turno(mensagem, {"role": "assistant", "content": texto})]
        self.sessoes.salvar(sessao)

        aprendeu = []
        novo = self.extrair(pergunta, texto)
        for chave, valor in novo.perfil.items():
            if perfil.get(chave) != valor:
                self.memoria.definir(usuario, chave, valor)
                aprendeu.append(f"{chave}: {valor}")
        for lembranca in novo.lembrancas:
            self.memoria.lembrar(usuario, lembranca)
            aprendeu.append(lembranca)
        return Resposta(texto, r.usage, lembrancas, compactou, aprendeu)
