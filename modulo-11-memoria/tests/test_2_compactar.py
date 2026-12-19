"""TODO 2: compactar em degraus."""

from test_1_janela import tamanho, textos, turnos

from chatbot.curto import compactar


class Resumidor:
    def __init__(self):
        self.chamadas = []

    def __call__(self, resumo, antigos):
        self.chamadas.append((resumo, textos(antigos)))
        return f"resumo de {'+'.join(textos(antigos))}"


def test_abaixo_do_limite_nao_mexe_em_nada():
    resumir, ts = Resumidor(), turnos(10, 10, 10)
    resumo, mantidos = compactar(ts, "antigo", limite=100, manter=15, resumir=resumir, contar=tamanho)
    assert (resumo, mantidos) == ("antigo", ts)
    assert resumir.chamadas == []  # resumir custa uma chamada ao modelo


def test_passou_do_limite_resume_os_antigos_e_guarda_os_recentes():
    resumir = Resumidor()
    resumo, mantidos = compactar(turnos(10, 10, 10, 10, 10), "", limite=40, manter=20, resumir=resumir, contar=tamanho)
    assert textos(mantidos) == ["r3", "r4"]
    assert resumir.chamadas == [("", ["r0", "r1", "r2"])]
    assert resumo == "resumo de r0+r1+r2"


def test_resumo_anterior_entra_no_novo():
    resumir = Resumidor()
    compactar(turnos(30, 30), "o que houve antes", limite=40, manter=30, resumir=resumir, contar=tamanho)
    assert resumir.chamadas == [("o que houve antes", ["r0"])]


def test_um_turno_enorme_sozinho_nao_tem_o_que_resumir():
    resumir, ts = Resumidor(), turnos(999)
    assert compactar(ts, "x", limite=10, manter=5, resumir=resumir, contar=tamanho) == ("x", ts)
    assert resumir.chamadas == []


def test_em_degraus_e_nao_a_cada_turno():
    """Depois de compactar, a conversa cresce varios turnos sem compactar de novo."""
    resumir, resumo, ts = Resumidor(), "", []
    for i in range(12):
        ts = [*ts, *turnos(10)]
        resumo, ts = compactar(ts, resumo, limite=60, manter=20, resumir=resumir, contar=tamanho)
    assert len(resumir.chamadas) == 2  # nos turnos 7 e 12 (limite 60, sobram 20), nao em todos
