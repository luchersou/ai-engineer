"""O que passa de uma etapa para a outra."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Documento:
    markdown: str
    arquivo: str


@dataclass(frozen=True)
class Trecho:
    texto: str  # o que o modelo le na hora de responder
    arquivo: str
    secao: str = ""
    contexto: str = ""  # frase que situa o trecho no documento (contextual retrieval)
    pai: str = ""  # texto da secao inteira (parent-document)
    imagem: Path | None = None  # se houver, `texto` e a descricao dela

    @property
    def texto_busca(self) -> str:
        """O que e indexado. Pode ser diferente do que o modelo le, e essa e a ideia
        por tras de metade das tecnicas deste modulo."""
        return "\n".join(p for p in (self.secao, self.contexto, self.texto) if p)

    @property
    def referencia(self) -> str:
        return f"{self.arquivo}, {self.secao}" if self.secao else self.arquivo
