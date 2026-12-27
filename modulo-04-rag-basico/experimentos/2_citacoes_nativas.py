"""Citacoes com o recurso nativo da API, para comparar com o [1][2] de geracao.py.

Em vez de pedir numeros no prompt, mandamos cada trecho como um bloco `document` com
citations ligado. A API devolve, junto de cada frase, o texto exato em que ela se apoia.
Nao da para citar um documento que nao existe, e nao ha o que conferir com regex.

Precisa do indice criado (rag indexar) e de credencial da Anthropic.
Uso: uv run python experimentos/2_citacoes_nativas.py "Posso levar acompanhante?"
"""

import sys

import anthropic

from rag import armazem
from rag.embedder import Embedder
from rag.geracao import MAX_TOKENS, MODELO

if len(sys.argv) < 2:
    sys.exit(__doc__)
sys.stdout.reconfigure(errors="replace")
pergunta = sys.argv[1]
with armazem.conectar() as conn:
    trechos = armazem.buscar(conn, Embedder().consulta(pergunta), k=4)

documentos = [
    {
        "type": "document",
        "title": t.referencia,
        "source": {"type": "text", "media_type": "text/plain", "data": t.texto},
        "citations": {"enabled": True},
    }
    for t in trechos
]
r = anthropic.Anthropic().messages.create(
    model=MODELO,
    max_tokens=MAX_TOKENS,
    system="Responda em portugues, de forma curta, usando somente os documentos. "
           "Se eles nao respondem, diga isso.",
    messages=[{"role": "user", "content": [*documentos, {"type": "text", "text": pergunta}]}],
)
for bloco in r.content:
    if bloco.type != "text":
        continue
    print(bloco.text)
    for c in bloco.citations or []:
        print(f"    <- {c.document_title}: \"{' '.join(c.cited_text.split())}\"")
