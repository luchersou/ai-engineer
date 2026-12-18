from rag.geracao import montar_mensagem
from rag.tipos import Trecho


def test_formato():
    trechos = [Trecho("Texto A", "manual.pdf", 2), Trecho("Texto B", "seguranca.md")]
    assert montar_mensagem("Pode?", trechos).strip() == """\
<fontes>
<fonte id="1" origem="manual.pdf, p. 2">
Texto A
</fonte>
<fonte id="2" origem="seguranca.md">
Texto B
</fonte>
</fontes>

Pergunta: Pode?"""
