"""O que passa de uma etapa para a outra."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Pagina:
    """Texto bruto que saiu de um arquivo. Markdown e HTML tem uma 'pagina' so."""

    texto: str
    arquivo: str
    numero: int | None = None


@dataclass(frozen=True)
class Trecho:
    """Um chunk. Carrega a origem desde o inicio: sem isso nao ha como citar a fonte."""

    texto: str
    arquivo: str
    pagina: int | None = None
    similaridade: float | None = None  # preenchida pela busca

    @property
    def referencia(self) -> str:
        return self.arquivo if self.pagina is None else f"{self.arquivo}, p. {self.pagina}"
