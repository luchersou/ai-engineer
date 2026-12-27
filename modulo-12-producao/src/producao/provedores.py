"""Quem gera a resposta. Tres provedores com a mesma cara, e o fallback entre eles.

Todo provedor e um gerador: solta Texto(...) aos pedacos e, no fim, um Uso(...) com os tokens.
Quando falha por algo que nao e culpa do codigo (fora do ar, limite de taxa, timeout), levanta
ErroProvedor. Qualquer outra excecao e bug, e o fallback NAO deve esconde-la.

  anthropic   a API da Anthropic (Opus 5.5 por padrao)
  ollama      modelo local (http://localhost:11434), gratis e sem chave
  eco         falso: devolve um trecho da primeira fonte, palavra por palavra. Serve para subir a
              stack inteira, encher os graficos e testar carga sem gastar nada. O "eco:instavel"
              falha em 30% das vezes, para ver o fallback acontecendo no dashboard.
"""

import json
import os
import random
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass


@dataclass(frozen=True)
class Texto:
    texto: str


@dataclass(frozen=True)
class Uso:
    provedor: str  # "anthropic", "ollama", "eco"
    modelo: str
    entrada: int
    saida: int


class ErroProvedor(RuntimeError):
    """O provedor nao conseguiu responder agora. Outro provedor talvez consiga."""

    def __init__(self, provedor: str, motivo: str) -> None:
        super().__init__(f"{provedor}: {motivo}")
        self.provedor = provedor
        self.motivo = motivo


class SemProvedor(RuntimeError):
    """Todos os provedores da lista falharam."""


Gerador = Callable[[str, list[dict]], Iterator[Texto | Uso]]


@dataclass(frozen=True)
class Provedor:
    nome: str  # "anthropic:claude-opus-5-5": e o que aparece nas metricas
    gerar: Gerador  # gerar(system, mensagens)


# --- Os tres provedores ----------------------------------------------------------------------

def anthropic_(modelo: str, cliente=None) -> Provedor:
    import anthropic

    cliente = cliente or anthropic.Anthropic(max_retries=1)  # o fallback e o nosso "retry"
    extras = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"} if "opus" in modelo else {}

    def gerar(system: str, mensagens: list[dict]) -> Iterator[Texto | Uso]:
        try:
            with cliente.beta.messages.stream(
                model=modelo, max_tokens=4000, system=system, messages=mensagens,
                output_config={"effort": "low"}, **extras,
            ) as stream:
                for pedaco in stream.text_stream:
                    yield Texto(pedaco)
                final = stream.get_final_message()
        except (anthropic.RateLimitError, anthropic.APIConnectionError, anthropic.InternalServerError) as erro:
            raise ErroProvedor("anthropic", type(erro).__name__) from erro
        except anthropic.APIStatusError as erro:
            if erro.status_code in (408, 409, 429) or erro.status_code >= 500:
                raise ErroProvedor("anthropic", f"HTTP {erro.status_code}") from erro
            raise  # 400, 401...: o pedido esta errado; outro provedor nao conserta o nosso bug
        if final.stop_reason == "refusal":
            raise ErroProvedor("anthropic", "recusa")
        u = final.usage
        entrada = u.input_tokens + (u.cache_read_input_tokens or 0) + (u.cache_creation_input_tokens or 0)
        yield Uso("anthropic", modelo, entrada, u.output_tokens)

    return Provedor(f"anthropic:{modelo}", gerar)


def ollama(modelo: str, url: str = os.getenv("OLLAMA_URL", "http://localhost:11434")) -> Provedor:
    import httpx

    def gerar(system: str, mensagens: list[dict]) -> Iterator[Texto | Uso]:
        # O Ollama nao entende blocos de conteudo: junta tudo em texto.
        def plano(m: dict) -> dict:
            c = m["content"]
            return {"role": m["role"], "content": c if isinstance(c, str) else "\n\n".join(b["text"] for b in c)}

        corpo = {"model": modelo, "stream": True, "messages": [{"role": "system", "content": system}, *map(plano, mensagens)]}
        try:
            with httpx.stream("POST", f"{url}/api/chat", json=corpo, timeout=httpx.Timeout(60, connect=2)) as r:
                if r.status_code != 200:
                    r.read()
                    raise ErroProvedor("ollama", f"HTTP {r.status_code}: {r.text[:100]}")
                for linha in r.iter_lines():
                    parte = json.loads(linha)
                    if parte.get("message", {}).get("content"):
                        yield Texto(parte["message"]["content"])
                    if parte.get("done"):
                        yield Uso("ollama", modelo, parte.get("prompt_eval_count", 0), parte.get("eval_count", 0))
        except httpx.TransportError as erro:
            raise ErroProvedor("ollama", type(erro).__name__) from erro

    return Provedor(f"ollama:{modelo}", gerar)


def eco(modelo: str = "eco", taxa_falha: float | None = None, atraso: float = 0.02, sorteio=random.random) -> Provedor:
    taxa = taxa_falha if taxa_falha is not None else (0.3 if modelo == "instavel" else 0.0)

    def gerar(system: str, mensagens: list[dict]) -> Iterator[Texto | Uso]:
        if sorteio() < taxa:
            time.sleep(atraso * 5)  # falhar tambem demora
            raise ErroProvedor("eco", "falha sorteada")
        blocos = mensagens[-1]["content"]
        fonte = next((b["text"] for b in blocos if b["text"].startswith("<fonte")), "")
        corpo = fonte.split("\n", 1)[1].rsplit("\n", 1)[0] if fonte else "Nao encontrei isso nos documentos."
        palavras = f"Segundo a fonte [1]: {corpo[:300]}".split(" ")
        for i, palavra in enumerate(palavras):
            time.sleep(atraso)
            yield Texto(palavra if i == 0 else " " + palavra)
        entrada = sum(len(b["text"]) for b in blocos) // 4 + len(system) // 4
        yield Uso("eco", modelo, entrada, len(palavras))

    return Provedor(f"eco:{modelo}", gerar)


def criar(especificacao: str) -> list[Provedor]:
    """ "anthropic:claude-opus-5-5,ollama:llama3.2" -> [Provedor, Provedor], na ordem de preferencia."""
    fabricas = {"anthropic": anthropic_, "ollama": ollama, "eco": eco}
    saida = []
    for item in especificacao.split(","):
        tipo, _, modelo = item.strip().partition(":")
        saida.append(fabricas[tipo](modelo) if modelo else fabricas[tipo]())
    return saida


# --- Fallback ------------------------------------------------------------------------------

def gerar_com_fallback(
    provedores: list[Provedor],
    system: str,
    mensagens: list[dict],
    ao_falhar: Callable[[str, ErroProvedor], None] = lambda nome, erro: None,
) -> Iterator[Texto | Uso]:
    """Tenta cada provedor na ordem, e passa adiante o que ele gerar.

    So funciona porque todo provedor tem a mesma "cara" (Texto, Uso, ErroProvedor). Sem essa
    padronizacao, cada troca de provedor seria um if no meio do servico.
    """
    motivos = []
    for provedor in provedores:
        comecou = False
        try:
            for ev in provedor.gerar(system, mensagens):
                comecou = comecou or isinstance(ev, Texto)
                yield ev
            return
        except ErroProvedor as erro:  # so ele: qualquer outra excecao e bug, e o fallback o esconderia
            if comecou:
                # A pessoa ja leu metade de uma resposta. Emendar o comeco de OUTRA, de outro modelo,
                # seria pior do que admitir o erro.
                raise
            ao_falhar(provedor.nome, erro)
            motivos.append(f"{provedor.nome}: {erro}")
    raise SemProvedor("; ".join(motivos))
