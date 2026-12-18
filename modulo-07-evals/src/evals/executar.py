"""Roda o RAG do modulo 6 sobre o golden e junta as metricas. PRONTO."""

from collections.abc import Callable

from rag.buscador import MODULO_4, MODULO_5, Buscador, Config
from rag.corretivo import NAO_SEI
from rag.geracao import reformular, responder

from .golden import Caso
from .juiz import (
    escolher_melhor,
    extrair_afirmacoes,
    fidelidade,
    gerar_perguntas,
    julgar_correcao,
    julgar_utilidade,
    verificar_afirmacoes,
    comparar_pareado,
)
from .llm import ClienteMedido
from .metricas import (
    evidencias_achadas,
    media,
    ndcg_em_k,
    precisao_de_contexto,
    rank_reciproco,
    recall_em_k,
    similaridade_media,
)

CONFIGS = {"modulo4": MODULO_4, "modulo5": MODULO_5, "avancado": Config()}
K = 4  # quantos trechos o modelo recebe
K_CANDIDATOS = 10  # quantos a busca tinha antes do corte


def _agrupar(linhas: list[dict], casos: list[Caso], metricas: tuple[str, ...]) -> dict:
    """Media de cada metrica no geral e por tipo de pergunta."""
    tipo = {c.id: c.tipo for c in casos}
    grupos = {"geral": linhas, **{t: [l for l in linhas if tipo[l["id"]] == t] for t in dict.fromkeys(tipo.values())}}
    return {nome: {m: media(l.get(m) for l in ls) for m in metricas} for nome, ls in grupos.items()}


# --- Busca: sem chave -----------------------------------------------------------------------

METRICAS_BUSCA = ("recall@4", "completo", "mrr", "ndcg@4", "precisao_ctx", "recall@10", "abstencao", "caracteres")


def avaliar_caso_busca(buscador: Buscador, caso: Caso) -> dict:
    trechos = buscador.buscar(caso.pergunta, K).trechos
    linha = {"id": caso.id, "fontes": [t.referencia for t in trechos], "caracteres": sum(len(t.texto) for t in trechos)}
    if not caso.tem_resposta:
        return {**linha, "abstencao": float(not trechos)}
    achadas = evidencias_achadas(caso, trechos)
    relevantes = [bool(a) for a in achadas]
    candidatos = buscador.buscar(caso.pergunta, K_CANDIDATOS).trechos
    total = len(caso.evidencias)
    recall = recall_em_k(achadas, total, len(achadas))  # tudo o que o modelo recebe
    return {
        **linha,
        "recall@4": recall,
        "completo": float(recall == 1.0),  # a regua do modulo 6
        "mrr": rank_reciproco(relevantes),
        "ndcg@4": ndcg_em_k(relevantes, len(relevantes)),
        "precisao_ctx": precisao_de_contexto(relevantes),
        "recall@10": recall_em_k(evidencias_achadas(caso, candidatos), total, len(candidatos)),
    }


def avaliar_busca(buscador: Buscador, casos: list[Caso]) -> dict:
    linhas = [avaliar_caso_busca(buscador, c) for c in casos]
    return {"resumo": _agrupar(linhas, casos, METRICAS_BUSCA), "casos": linhas}


# --- Geracao: com chave ---------------------------------------------------------------------

def gerar_respostas(
    cliente: ClienteMedido, buscador: Buscador, casos: list[Caso], avancado: bool, aviso: Callable = print
) -> list[dict]:
    """Gera e grava. Julgar depois, separado, permite trocar o juiz sem pagar a geracao de novo."""
    registros = []
    for i, c in enumerate(casos, start=1):
        cliente.zerar()
        refazer = (lambda p: reformular(cliente, p)) if buscador.config.corretivo else None
        busca = buscador.buscar(c.pergunta, K, refazer)
        texto = responder(cliente, c.pergunta, busca.trechos, autocritica=avancado)
        registros.append(
            {
                "id": c.id,
                "resposta": texto,
                "caminho": busca.caminho,
                # imagem vai como a descricao: o juiz confere contra o texto, nao contra o grafico
                "fontes": [{"referencia": t.referencia, "texto": t.texto} for t in busca.trechos],
                **cliente.medida(),
            }
        )
        aviso(f"  {i}/{len(casos)} {c.id}: {cliente.chamadas} chamada(s), {cliente.segundos:.1f}s")
    return registros


# --- Julgamento: com chave ------------------------------------------------------------------

METRICAS_RESPOSTA = (
    "correta", "abstencao", "fidelidade", "relevancia", "precisao_ctx_juiz",
    "chamadas", "tokens_entrada", "tokens_saida", "segundos",
)


def recusou(texto: str) -> bool:
    return NAO_SEI in texto


def julgar_registro(juiz, embedder, caso: Caso, registro: dict) -> dict:
    resposta = registro["resposta"]
    fontes = [f["texto"] for f in registro["fontes"]]
    custo = {m: registro[m] for m in ("chamadas", "tokens_entrada", "tokens_saida", "segundos")}
    linha = {"id": caso.id, "resposta": resposta, **custo}

    if not caso.tem_resposta:  # nada a julgar alem de: recusou?
        return {**linha, "abstencao": float(recusou(resposta))}
    if recusou(resposta):  # resposta errada sem gastar o juiz; a busca ainda e julgada
        linha |= {"correta": 0.0, "motivo": "recusou uma pergunta que tem resposta"}
    else:
        v = julgar_correcao(juiz, caso.pergunta, caso.resposta, resposta)
        f = fidelidade(
            resposta,
            lambda r: extrair_afirmacoes(juiz, caso.pergunta, r),
            lambda afs: verificar_afirmacoes(juiz, afs, fontes),
            NAO_SEI,
        )
        geradas = gerar_perguntas(juiz, resposta)
        linha |= {
            "correta": float(v.correta),
            "motivo": v.motivo,
            "fidelidade": f.nota,
            "sem_apoio": f.sem_apoio,
            "relevancia": similaridade_media(embedder.consulta(caso.pergunta), embedder.documentos(geradas)),
        }
    uteis = julgar_utilidade(juiz, caso.pergunta, caso.resposta, fontes)
    return {**linha, "precisao_ctx_juiz": precisao_de_contexto(uteis)}


def julgar_respostas(juiz, embedder, casos: list[Caso], registros: list[dict], aviso: Callable = print) -> dict:
    por_id = {c.id: c for c in casos}
    linhas = []
    for i, r in enumerate(registros, start=1):
        linhas.append(julgar_registro(juiz, embedder, por_id[r["id"]], r))
        aviso(f"  {i}/{len(registros)} {r['id']}")
    julgados = [por_id[r["id"]] for r in registros]
    return {"resumo": _agrupar(linhas, julgados, METRICAS_RESPOSTA), "casos": linhas}


# --- Comparacao pareada ---------------------------------------------------------------------

def comparar_respostas(juiz, casos: list[Caso], a: list[dict], b: list[dict]) -> dict:
    """A contra B, so nas perguntas com resposta que as duas rodadas tem."""
    respostas_b = {r["id"]: r["resposta"] for r in b}
    contagem = {"A": 0, "B": 0, "empate": 0, "inconsistente": 0}
    por_id = {c.id: c for c in casos}
    for r in a:
        caso = por_id.get(r["id"])
        if caso is None or not caso.tem_resposta or r["id"] not in respostas_b:
            continue
        p = comparar_pareado(
            lambda x, y: escolher_melhor(juiz, caso.pergunta, caso.resposta, x, y),
            r["resposta"],
            respostas_b[r["id"]],
        )
        contagem[p.vencedor] += 1
        contagem["inconsistente"] += not p.consistente
    return contagem
