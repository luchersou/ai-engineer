from rag.pais import expandir_para_pais
from rag.tipos import Trecho

F1 = Trecho("vidro", "m.md", "Pilha", pai="vidro e altura")
F2 = Trecho("altura", "m.md", "Pilha", pai="vidro e altura")
OUTRO = Trecho("prazo", "c.md", "Pilha", pai="prazo e multa")  # mesma secao, outro arquivo
IMAGEM = Trecho("descricao", "g.png")


def test_entrega_a_secao_inteira():
    assert [t.texto for t in expandir_para_pais([F1], k=4)] == ["vidro e altura"]


def test_irmaos_viram_um_pai_so_na_posicao_do_melhor():
    achados = expandir_para_pais([F1, OUTRO, F2], k=4)
    assert [t.texto for t in achados] == ["vidro e altura", "prazo e multa"]


def test_k_conta_pais_e_nao_filhos():
    assert len(expandir_para_pais([F1, F2, OUTRO], k=2)) == 2
    assert len(expandir_para_pais([F1, OUTRO, IMAGEM], k=2)) == 2


def test_sem_pai_fica_como_esta():
    assert expandir_para_pais([IMAGEM], k=4) == [IMAGEM]
