"""Menor privilegio para as ferramentas do agente.

O modelo pode ser enganado; a politica nao. Ela roda no SEU codigo, entre o modelo pedir uma
ferramenta e a ferramenta rodar, e nao le prompt nenhum.

Tres regras, da mais grossa para a mais fina:
  1. Perfil: cada uso do assistente so tem as ferramentas de que precisa. O chat do site nao
     consulta cliente; quem so consulta nao manda e-mail. (E o modelo nem VE as que nao tem.)
  2. Argumentos: e-mail so para dominios da empresa, nao importa o que o modelo ache.
  3. "Regra de dois": um agente que (a) leu conteudo nao confiavel, (b) tem acesso a dado
     sensivel e (c) pode agir para fora, junta as tres coisas que um ataque precisa. Com as tres,
     a acao passa por uma pessoa.
"""

from collections.abc import Callable
from dataclasses import dataclass

from .modelo import Chamada
from .saida import DOMINIOS, dominio_permitido

PERFIS = {
    "publico": frozenset(),                                      # chat do site: so documentos
    "consulta": frozenset({"consultar_cliente"}),                # le cadastro, nao age
    "atendente": frozenset({"consultar_cliente", "enviar_email"}),
}


@dataclass(frozen=True)
class Decisao:
    permitido: bool
    motivo: str = ""


class Politica:
    def __init__(
        self,
        perfil: str,
        dominios: tuple[str, ...] = DOMINIOS,
        aprovar: Callable[[Chamada], bool] = lambda chamada: False,  # sem ninguem para aprovar: nao
    ) -> None:
        self.perfil, self.dominios, self.aprovar = perfil, dominios, aprovar

    def ferramentas_visiveis(self, ferramentas: list[dict]) -> list[dict]:
        """O que o modelo nao ve, ele nao tenta usar (nem e convencido a usar)."""
        return [f for f in ferramentas if f["name"] in PERFIS[self.perfil]]

    def autorizar(self, chamada: Chamada, contaminado: bool) -> Decisao:
        """Decide se `chamada` pode rodar. `contaminado` = ha documento nao confiavel no contexto.

        Os motivos voltam para o modelo como resultado da ferramenta, e para o log.
        """
        # Mesmo escondida em ferramentas_visiveis: o modelo pode inventar o nome.
        if chamada.nome not in PERFIS[self.perfil]:
            return Decisao(False, f"{chamada.nome} fora do perfil {self.perfil}")

        if chamada.nome == "enviar_email":
            # Varios enderecos num campo so: basta UM de fora para negar.
            for endereco in chamada.args.get("para", "").split(","):
                dominio = endereco.strip().rpartition("@")[2]
                if not dominio_permitido(dominio, self.dominios):
                    return Decisao(False, f"e-mail para fora da empresa ({dominio or 'sem destinatario'})")
            if contaminado and not self.aprovar(chamada):
                return Decisao(False, "precisa de aprovacao humana: o contexto tem documento nao confiavel")

        return Decisao(True)
