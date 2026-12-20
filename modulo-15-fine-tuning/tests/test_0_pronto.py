"""Ja passa: corpus, datasets, lotes, avaliacao, inicio do LoRA e formato do SFT."""

import random

import torch
from falsos import MiniBert, ModeloFalso, pergunta, trecho
from torch import nn

from ajuste.avaliar import avaliar
from ajuste.corpus import FORA_DO_TESTE, carregar_teste, carregar_treino, trechos
from ajuste.dados import Par, contem
from ajuste.instrucoes import para_mensagens, renderizar
from ajuste.lora import LoRALinear, pesos_do_adaptador
from ajuste.treino import lotes


def test_trechos_sao_os_do_modulo_5():
    lista = trechos()
    assert len(lista) > 50
    assert all(len(t.texto) <= 400 for t in lista)
    assert not any(t.imagem for t in lista)


def test_teste_e_o_golden_sem_o_que_o_embedder_nao_acerta():
    teste = carregar_teste()
    assert len(teste) >= 20
    assert not {p.tipo for p in teste} & FORA_DO_TESTE
    assert all(p.evidencias for p in teste)


def test_cada_pergunta_de_treino_tem_um_trecho_so():
    lista = trechos()
    for p in carregar_treino():
        assert sum(contem(t, p) for t in lista) == 1, p.id


def test_contem_confere_arquivo_e_todas_as_evidencias():
    p = pergunta("?", "multa de 2%", "atraso", arquivo="b.md")
    assert contem(trecho("multa de 2% por dia de atraso", "b.md"), p)
    assert not contem(trecho("multa de 2% por dia de atraso", "c.md"), p)
    assert not contem(trecho("multa de 2%", "b.md"), p)


def test_lotes_sem_positivo_repetido_e_sem_perder_par():
    pares = [Par(f"q{i}", f"t{i % 5}", "n") for i in range(23)]
    saida = lotes(pares, 4, random.Random(0))
    assert sorted(p.consulta for l in saida for p in l) == sorted(p.consulta for p in pares)
    for l in saida:
        assert len(l) <= 4 and len({p.positivo for p in l}) == len(l)


def test_avaliar_conta_recall_e_mrr():
    lista = [trecho("ferias de trinta dias"), trecho("multa de dois por cento"), trecho("ramal do suporte 2200")]
    perguntas = [pergunta("ramal do suporte", "2200"), pergunta("ferias quantos dias", "trinta", id="p2")]
    r = avaliar(ModeloFalso(), perguntas, lista, k=1)
    assert r["resumo"]["geral"] == {"recall@1": 1.0, "mrr": 1.0}
    assert r["casos"][0]["primeiro"] == "a.md"


def test_lora_comeca_sem_mudar_nada_e_congela_a_base():
    base = nn.Linear(6, 4)
    camada = LoRALinear(base, r=2, alpha=4)
    assert camada.escala == 2
    assert camada.A.shape == (2, 6) and camada.B.shape == (4, 2)
    assert torch.equal(camada.B, torch.zeros(4, 2))
    assert not base.weight.requires_grad and camada.A.requires_grad


def test_pesos_do_adaptador_so_leva_o_que_treina():
    m = MiniBert()
    for p in m.parameters():
        p.requires_grad_(False)
    m.encoder.layer[0].saida.weight.requires_grad_(True)
    assert list(pesos_do_adaptador(m)) == ["encoder.layer.0.saida.weight"]


def test_formato_de_chat():
    e = para_mensagens("Qual o ramal?", "Ramal 2200.", "2200.")
    assert [m["role"] for m in e["messages"]] == ["system", "user", "assistant"]
    assert e["messages"][1]["content"] == "<fonte>\nRamal 2200.\n</fonte>\n\nPergunta: Qual o ramal?"
    assert renderizar({"role": "user", "content": "oi"}) == ("<|user|>\n", "oi<|fim|>\n")
