"""A busca em LangChain, avaliada pela suite do modulo 7. Sem chave.

    uv run --group evals python experimentos/avaliar_com_evals.py

O modulo 7 nao precisou mudar: `avaliar_busca` so usa `buscador.buscar(pergunta, k).trechos`, e de
cada trecho le `arquivo`, `texto` e `referencia`. Um adaptador de dez linhas da essa cara ao funil
do LangChain. E a vantagem de a suite depender de uma interface, e nao de uma classe.

Lado a lado com a config `modulo5` do modulo 6: os mesmos documentos, o mesmo golden, a mesma regua.
"""

import sys
from types import SimpleNamespace

from evals.executar import CONFIGS, METRICAS_BUSCA, avaliar_busca
from evals.golden import carregar_golden
from langchain_core.documents import Document
from rag.base import RAIZ, Embedder, Reranker, ler_documentos
from rag.buscador import Buscador

from rag_lc.busca import Config, cortar, indexar, montar_buscador
from rag_lc.leitores import LEITORES
from rag_lc.modelos import CrossEncoder, EmbeddingsLocais, Reordenador

sys.stdout.reconfigure(errors="replace")


class Adaptador:
    """O funil do LangChain (pergunta -> list[Document]) com a cara do Buscador do modulo 6."""

    def __init__(self, documentos: list[Document], config: Config) -> None:
        self.trechos, self.config = cortar(documentos, config), config
        self.loja = indexar(self.trechos, EmbeddingsLocais())
        self.reranker = Reordenador(pontuar=CrossEncoder().pontuar)

    def buscar(self, pergunta: str, k: int) -> SimpleNamespace:
        docs = montar_buscador(self.trechos, self.loja, self.config, self.reranker, k).invoke(pergunta)
        return SimpleNamespace(trechos=[
            SimpleNamespace(
                arquivo=d.metadata["arquivo"],
                texto=d.page_content,
                referencia=f"{d.metadata['arquivo']}, {d.metadata.get('secao', '')}",
            )
            for d in docs
        ])


# Os documentos do golden sao os do modulo 6, que nao tem metadados.json: la nada esta vencido.
documentos = [
    Document(LEITORES[c.suffix](c), metadata={"arquivo": c.name, "vigente": True, "area": "geral", "titulo": c.stem})
    for c in sorted((RAIZ / "documentos").iterdir())
    if c.suffix in LEITORES
]
casos = carregar_golden()
versoes = {
    "modulo 5, na unha": Buscador(ler_documentos(), CONFIGS["modulo5"], Embedder(), Reranker()),
    "modulo 8, LangChain": Adaptador(documentos, Config()),
}

print(f"{len(casos)} perguntas\n\n{'':<21}" + "".join(f"{m:>14}" for m in METRICAS_BUSCA))
linhas = {}
for nome, buscador in versoes.items():
    resultado = avaliar_busca(buscador, casos)
    linhas[nome] = {c["id"]: c for c in resultado["casos"]}
    geral = resultado["resumo"]["geral"]
    print(f"{nome:<21}" + "".join(f"{geral[m]:>14.2f}" for m in METRICAS_BUSCA), flush=True)

a, b = linhas.values()
diferentes = [i for i in a if a[i].get("mrr") != b[i].get("mrr") or a[i].get("recall@4") != b[i].get("recall@4")]
print(f"\nperguntas com nota diferente: {diferentes or 'nenhuma'}")
for i in diferentes:
    print(f"  {i}\n    na unha:   {a[i]['fontes']}\n    LangChain: {b[i]['fontes']}")
