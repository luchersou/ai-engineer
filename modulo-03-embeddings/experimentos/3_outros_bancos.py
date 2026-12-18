"""A mesma busca no Qdrant e no Chroma, PRONTA, para comparar com o seu banco.py.

Os dois rodam aqui dentro do processo, sem Docker. Serve para comparar a API e os
resultados, NAO a velocidade: o Qdrant em memoria e um modo de testes, sem indice HNSW.

Uso: uv run --group bancos python experimentos/3_outros_bancos.py "quero tirar uns dias de descanso"
"""

import sys

import chromadb
from chromadb.config import Settings
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from busca.cli import carregar_textos
from busca.embedders import EmbedderLocal

pergunta = sys.argv[1] if len(sys.argv) > 1 else "quero tirar uns dias de descanso"
embedder = EmbedderLocal()
textos = carregar_textos()
vetores = embedder.documentos(textos)
consulta = embedder.consulta(pergunta)

# --- Qdrant: banco so de vetores. Cada ponto = id + vetor + payload (um JSON livre).
qdrant = QdrantClient(":memory:")
qdrant.create_collection(
    "textos", vectors_config=VectorParams(size=embedder.dimensoes, distance=Distance.COSINE)
)
qdrant.upsert("textos", [
    PointStruct(id=i, vector=v.tolist(), payload={"texto": t})
    for i, (t, v) in enumerate(zip(textos, vetores))
])
print("Qdrant (devolve similaridade)")
for p in qdrant.query_points("textos", query=consulta.tolist(), limit=3).points:
    print(f"{p.score:6.3f}  {p.payload['texto']}")

# --- Chroma: feito para prototipar. Guarda texto e vetor juntos, sem schema.
chroma = chromadb.EphemeralClient(settings=Settings(anonymized_telemetry=False))
colecao = chroma.create_collection("textos", configuration={"hnsw": {"space": "cosine"}}, embedding_function=None)
colecao.add(ids=[str(i) for i in range(len(textos))], documents=textos, embeddings=vetores)
r = colecao.query(query_embeddings=[consulta], n_results=3)
print("\nChroma (devolve distancia; aqui convertida)")
for texto, distancia in zip(r["documents"][0], r["distances"][0]):
    print(f"{1 - distancia:6.3f}  {texto}")
