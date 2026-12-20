"""TODO 6: mascara_de_perda."""

from ajuste.instrucoes import IGNORAR, mascara_de_perda


def letras(texto: str) -> list[int]:
    """Um token por caractere: facil de conferir."""
    return [ord(c) for c in texto]


def texto(ids: list[int]) -> str:
    return "".join(chr(i) for i in ids if i != IGNORAR)


CONVERSA = [
    {"role": "system", "content": "regras"},
    {"role": "user", "content": "oi"},
    {"role": "assistant", "content": "ola"},
]


def test_ids_sao_a_conversa_inteira_renderizada():
    ids, rotulos = mascara_de_perda(CONVERSA, letras)
    assert texto(ids) == "<|system|>\nregras<|fim|>\n<|user|>\noi<|fim|>\n<|assistant|>\nola<|fim|>\n"
    assert len(rotulos) == len(ids)


def test_perda_so_na_resposta_e_no_fim():
    _, rotulos = mascara_de_perda(CONVERSA, letras)
    assert texto(rotulos) == "ola<|fim|>\n"  # nem o cabecalho do assistant entra
    assert rotulos[-len("ola<|fim|>\n"):] == letras("ola<|fim|>\n")


def test_duas_respostas():
    conversa = CONVERSA + [{"role": "user", "content": "e?"}, {"role": "assistant", "content": "nada"}]
    _, rotulos = mascara_de_perda(conversa, letras)
    assert texto(rotulos) == "ola<|fim|>\nnada<|fim|>\n"


def test_tokeniza_cabecalho_e_corpo_separados():
    vistos = []
    mascara_de_perda(CONVERSA[2:], lambda t: vistos.append(t) or letras(t))
    assert vistos == ["<|assistant|>\n", "ola<|fim|>\n"]
