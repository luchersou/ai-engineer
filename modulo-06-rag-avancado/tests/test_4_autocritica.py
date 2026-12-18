from rag.corretivo import NAO_SEI, Critica, gerar_com_autocritica

RUIM = Critica(False, "valor trocado")
BOA = Critica(True)


def rodar(respostas, criticas, **kwargs):
    recebidas, criticadas = [], []
    r, c = iter(respostas), iter(criticas)

    def gerar(critica):
        recebidas.append(critica)
        return next(r)

    def criticar(resposta):
        criticadas.append(resposta)
        return next(c)

    return gerar_com_autocritica(gerar, criticar, **kwargs), recebidas, criticadas


def test_aprovada_de_primeira():
    assert rodar(["a"], [BOA]) == ("a", [None], ["a"])


def test_a_critica_chega_na_segunda_versao():
    assert rodar(["a", "b"], [RUIM, BOA]) == ("b", [None, "valor trocado"], ["a", "b"])


def test_reprovada_ate_o_fim_nao_chega_ao_usuario():
    final, recebidas, criticadas = rodar(["a", "b", "c"], [RUIM, RUIM, RUIM], max_tentativas=3)
    assert final == NAO_SEI
    assert len(recebidas) == len(criticadas) == 3


def test_nao_sei_nao_precisa_de_critica():
    assert rodar([NAO_SEI], []) == (NAO_SEI, [None], [])
