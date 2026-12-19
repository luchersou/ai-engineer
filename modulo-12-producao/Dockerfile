# Contexto de build = raiz do repo (o compose cuida disso), porque o modulo 12 depende do modulo 6.
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

# Primeiro so o que define as dependencias: enquanto pyproject/uv.lock nao mudarem, o Docker
# reaproveita esta camada e nao reinstala nada quando voce mexe no codigo.
COPY modulo-06-rag-avancado/pyproject.toml modulo-06-rag-avancado/
COPY modulo-06-rag-avancado/src modulo-06-rag-avancado/src
COPY modulo-12-producao/pyproject.toml modulo-12-producao/uv.lock modulo-12-producao/
WORKDIR /app/modulo-12-producao
RUN uv sync --locked --no-dev --no-install-project

# Depois o resto: documentos do modulo 6 e o codigo do modulo 12.
COPY modulo-06-rag-avancado/documentos /app/modulo-06-rag-avancado/documentos
COPY modulo-12-producao/src src
RUN uv sync --locked --no-dev

ENV HOST=0.0.0.0 PORTA=8000 PYTHONUNBUFFERED=1
EXPOSE 8000
# Os modelos de embedding/reranking ficam em /app/.cache (volume): baixados uma vez, nao na imagem.
CMD [".venv/bin/api"]
