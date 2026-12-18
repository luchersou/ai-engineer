"""Refaz com a API os arquivos preparados de dados/: contextos, imagens e grafo.

Ja vem uma versao pronta de cada um, entao so rode isto se mudar os documentos ou para
comparar o seu resultado. Usa a API e custa dinheiro. Precisa do TODO 2.

Grava em dados/*.novo.json, para voce comparar antes de substituir.

Cuidado com o grafo: cada documento e lido sozinho. O fato "Bussola emite o codigo RN-5204"
junta a regra de sistemas.md com a lista de codigos-de-erro.md, e pode nao aparecer aqui.

Uso: uv run python experimentos/preparar.py contextos|imagens|grafo
"""

import json
import sys

import anthropic

from rag.base import RAIZ, ler_documentos, secoes
from rag.preparo import descrever_imagem, extrair_triplas, gerar_contexto

# So estes tem secoes que nao dizem de quem falam. Contextualizar tudo custaria mais.
COM_CONTEXTO = "contrato-"
COM_GRAFO = ("contrato-", "sistemas", "equipes", "carteira")

if len(sys.argv) != 2 or sys.argv[1] not in ("contextos", "imagens", "grafo"):
    sys.exit(__doc__)
alvo = sys.argv[1]
cliente = anthropic.Anthropic()
documentos = ler_documentos()

if alvo == "contextos":
    saida = {
        f"{d.arquivo}|{secao}": gerar_contexto(cliente, d.markdown, f"{secao}\n{corpo}")
        for d in documentos if d.arquivo.startswith(COM_CONTEXTO)
        for secao, corpo in secoes(d.markdown)
    }
elif alvo == "imagens":
    saida = {c.name: descrever_imagem(cliente, c) for c in sorted((RAIZ / "documentos").glob("*.png"))}
else:
    saida = [
        {**tripla, "arquivo": d.arquivo}
        for d in documentos if d.arquivo.startswith(COM_GRAFO)
        for tripla in extrair_triplas(cliente, d.markdown)
    ]

destino = RAIZ / "dados" / f"{alvo}.novo.json"
destino.write_text(json.dumps(saida, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"{len(saida)} itens em {destino.name}. Compare com {alvo}.json antes de trocar.")
