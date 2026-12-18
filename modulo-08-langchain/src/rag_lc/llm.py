"""O modelo de chat. PRONTO."""

import os

from langchain_anthropic import ChatAnthropic

MODELO = os.getenv("RAG_MODELO", "claude-opus-5-5")


def criar_llm() -> ChatAnthropic:
    # Sem api_key aqui: o ChatAnthropic deixa o SDK achar a credencial sozinho,
    # entao `ant auth login` funciona como nos outros modulos.
    return ChatAnthropic(model=MODELO, max_tokens=8000, effort="low")
