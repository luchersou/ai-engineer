"""TODO 1: a janela de turnos recentes."""

from chatbot.curto import janela
from chatbot.sessoes import Turno


def turnos(*tamanhos):
    """Turnos cujo 'tamanho' e o numero que o teste escolheu (contar = lambda t: tamanho)."""
    return [Turno({"role": "user", "content": [{"type": "text", "text": str(n)}]}, {"role": "assistant", "content": f"r{i}"})
            for i, n in enumerate(tamanhos)]


def tamanho(t):
    return int(t.usuario["content"][0]["text"])


def textos(ts):
    return [t.assistente["content"] for t in ts]


def test_guarda_os_mais_recentes_que_cabem():
    assert textos(janela(turnos(10, 10, 10, 10), 25, tamanho)) == ["r2", "r3"]


def test_cabe_tudo():
    assert textos(janela(turnos(10, 10), 100, tamanho)) == ["r0", "r1"]


def test_para_no_primeiro_que_estoura():
    # O r1 (50) estoura. O r0 (5) caberia, mas pular um turno no meio deixaria um buraco na conversa.
    assert textos(janela(turnos(5, 50, 10), 30, tamanho)) == ["r2"]


def test_o_ultimo_turno_entra_sempre():
    assert textos(janela(turnos(10, 999), 50, tamanho)) == ["r1"]


def test_vazia():
    assert janela([], 100, tamanho) == []


def test_contagem_padrao_e_em_tokens_estimados():
    grandes = [Turno({"role": "user", "content": [{"type": "text", "text": "x" * 350}]}, {"role": "assistant", "content": "y" * 350})
               for _ in range(5)]  # ~200 tokens cada
    assert len(janela(grandes, 450)) == 2
