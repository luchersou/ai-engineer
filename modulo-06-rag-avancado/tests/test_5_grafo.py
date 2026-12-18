from rag.grafo import Tripla, buscar_no_grafo, vizinhanca

T = {
    "lidera": Tripla("Helena", "lidera", "Atlas", "e.md"),
    "sede": Tripla("Atlas", "fica em", "Curitiba", "e.md"),
    "cuida": Tripla("Atlas", "cuida de", "Bussola", "s.md"),
    "emite": Tripla("Bussola", "emite", "RN-5204", "s.md"),
    "longe": Tripla("Marcos", "lidera", "Prisma", "e.md"),
}
GRAFO = list(T.values())


def test_um_salto_nas_duas_direcoes():
    assert vizinhanca(GRAFO, {"Bussola"}, saltos=1) == [T["cuida"], T["emite"]]


def test_cada_salto_alcanca_mais_longe():
    assert vizinhanca(GRAFO, {"RN-5204"}, saltos=2) == [T["emite"], T["cuida"]]
    assert vizinhanca(GRAFO, {"RN-5204"}, saltos=3) == [T["emite"], T["cuida"], T["lidera"], T["sede"]]


def test_ciclo_termina_e_nao_repete():
    ciclo = [Tripla("A", "r", "B", "x"), Tripla("B", "r", "C", "x"), Tripla("C", "r", "A", "x")]
    assert sorted(map(str, vizinhanca(ciclo, {"A"}, saltos=50))) == sorted(map(str, ciclo))


def test_entidade_desconhecida():
    assert vizinhanca(GRAFO, {"Ninguem"}, saltos=3) == []


def test_fatos_entram_como_um_trecho():
    (trecho,) = buscar_no_grafo(GRAFO, "de quem é o RN-5204?")
    assert "Helena lidera Atlas (fonte: e.md)" in trecho.texto
    assert "Marcos" not in trecho.texto
    assert buscar_no_grafo(GRAFO, "oi") == []
