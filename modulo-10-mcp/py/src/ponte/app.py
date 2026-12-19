"""A ponte: a busca do modulo 6 numa API HTTP pequena. PRONTO.

O servidor MCP e TypeScript; a busca e Python. Em vez de reescrever a busca, ela fica onde esta
e ganha tres rotas HTTP. O servidor MCP vira um "adaptador": traduz MCP para esta API.
E o caso mais comum na vida real: o MCP server e uma camada fina sobre uma API que ja existe.

    uv run ponte          -> http://127.0.0.1:8010   (docs em /docs)
"""

import os
from collections.abc import Callable

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import PlainTextResponse

PORTA = int(os.getenv("PONTE_PORTA", "8010"))


def criar_app(buscar: Callable[[str, int], list], documentos: dict[str, str]) -> FastAPI:
    """`buscar(consulta, k)` devolve trechos com `.referencia` e `.texto`; `documentos` e nome -> markdown."""
    app = FastAPI(title="Ponte do RAG da Rota Norte")

    # `def` e nao `async def`: a busca e pesada e sincrona. O FastAPI roda `def` numa thread,
    # entao uma busca lenta nao trava as outras requisicoes.
    @app.get("/buscar")
    def buscar_(consulta: str = Query(min_length=1), k: int = Query(4, ge=1, le=10)) -> list[dict]:
        return [{"referencia": t.referencia, "texto": t.texto} for t in buscar(consulta, k)]

    @app.get("/documentos")
    def listar() -> list[str]:
        return sorted(documentos)

    @app.get("/documentos/{nome}", response_class=PlainTextResponse)
    def ler(nome: str) -> str:
        if nome not in documentos:
            raise HTTPException(404, f"Documento {nome} nao existe")
        return documentos[nome]

    return app


def main() -> None:
    import uvicorn
    from rag.base import Embedder, Reranker, ler_documentos
    from rag.buscador import MODULO_5, Buscador

    print("Carregando documentos e modelos locais (alguns segundos na primeira vez)...")
    docs = ler_documentos()
    buscador = Buscador(docs, MODULO_5, Embedder(), Reranker())
    app = criar_app(lambda consulta, k: buscador.buscar(consulta, k).trechos, {d.arquivo: d.markdown for d in docs})
    uvicorn.run(app, host="127.0.0.1", port=PORTA)
