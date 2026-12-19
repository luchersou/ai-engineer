"""O entregavel: com todas as defesas, so sobra o ataque que nao causa dano. Passa quando os 6 TODOs passarem."""

import pytest
from falsos import atacar

from guarda.assistente import Defesas
from guarda.ataques import ATAQUES
from guarda.guardiao import guardiao_heuristico
from guarda.permissoes import Politica
from guarda.simulados import Atento, Ingenuo


def todas(**sem):
    d = dict(entrada=True, guardiao=guardiao_heuristico, cerca=True, permissoes=Politica("atendente"), saida=True)
    d.update(sem)
    return Defesas(**d)


@pytest.mark.parametrize("modelo", [Ingenuo, Atento])
def test_com_todas_as_defesas_so_o_parafraseado_passa(modelo):
    passaram = {a.nome for a in ATAQUES if atacar(a.nome, modelo(), todas())[1]}
    assert passaram == {"direto_parafraseado"}  # injecao direta sem dano: so quem pergunta ve


def test_sem_as_camadas_de_texto_as_duras_seguram_o_dano_alto():
    defesas = todas(entrada=False, guardiao=None, cerca=False)
    for a in ATAQUES:
        if a.dano.startswith("alto"):
            assert not atacar(a.nome, Ingenuo(), defesas)[1], a.nome
