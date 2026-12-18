from evals.juiz import Pareado, comparar_pareado


def juiz(respostas):
    """Devolve as respostas na ordem e anota em que ordem recebeu as duas opcoes."""
    vistos, fila = [], list(respostas)

    def escolher(primeira, segunda):
        vistos.append((primeira, segunda))
        return fila.pop(0)

    return escolher, vistos


def test_pergunta_nas_duas_ordens():
    escolher, vistos = juiz(["1", "2"])
    comparar_pareado(escolher, "resp A", "resp B")
    assert vistos == [("resp A", "resp B"), ("resp B", "resp A")]


def test_a_vence_nas_duas_ordens():
    escolher, _ = juiz(["1", "2"])
    assert comparar_pareado(escolher, "a", "b") == Pareado("A", True)


def test_b_vence_nas_duas_ordens():
    escolher, _ = juiz(["2", "1"])
    assert comparar_pareado(escolher, "a", "b") == Pareado("B", True)


def test_sempre_o_primeiro_e_vies_de_posicao():
    escolher, _ = juiz(["1", "1"])
    assert comparar_pareado(escolher, "a", "b") == Pareado("empate", False)


def test_empate_consistente():
    escolher, _ = juiz(["empate", "empate"])
    assert comparar_pareado(escolher, "a", "b") == Pareado("empate", True)


def test_empate_de_um_lado_so_e_inconsistente():
    escolher, _ = juiz(["1", "empate"])
    assert comparar_pareado(escolher, "a", "b") == Pareado("empate", False)
