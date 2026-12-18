"""Registro dos provedores. Todos expoem criar_cliente() e gerar() com a mesma assinatura."""

from types import ModuleType

from . import anthropic_api, gemini_api, ollama_local, openai_api

PROVEDORES: dict[str, ModuleType] = {
    "anthropic": anthropic_api,
    "openai": openai_api,
    "gemini": gemini_api,
    "ollama": ollama_local,
}

# Compare modelos do mesmo nivel: um grande contra um pequeno nao diz nada sobre o provedor.
MODELOS: dict[str, dict[str, str]] = {
    "padrao": {
        "anthropic": "claude-opus-5-5",
        "openai": "gpt-6.2-sol",
        "gemini": "gemini-4-hydrogen",
        "ollama": "llama3.2",
    },
    "pequeno": {
        "anthropic": "claude-haiku-5-5",
        "openai": "gpt-6-luna",
        "gemini": "gemini-3.5-flash-lite",
        "ollama": "llama3.2",
    },
}
