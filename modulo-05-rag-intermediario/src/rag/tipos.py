"""O que passa de uma etapa para a outra."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Documento:
    markdown: str  # todo formato vira Markdown, para o chunker enxergar os titulos
    arquivo: str
    area: str
    vigente: bool


@dataclass(frozen=True)  # frozen deixa usar o Trecho como chave de dict (util no TODO 4)
class Trecho:
    texto: str
    arquivo: str
    area: str = ""
    vigente: bool = True
    secao: str = ""  # ex.: "Manual de Viagens > 3. Hospedagem"

    @property
    def texto_busca(self) -> str:
        """O que e indexado. A secao da contexto: 'R$ 340 por noite' sozinho nao diz de que."""
        return f"{self.secao}\n{self.texto}" if self.secao else self.texto

    @property
    def referencia(self) -> str:
        return f"{self.arquivo}, {self.secao}" if self.secao else self.arquivo
