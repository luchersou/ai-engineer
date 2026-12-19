"""A memoria de curto prazo, gravada: cada sessao e uma conversa. PRONTO.

Os turnos ficam guardados EXATAMENTE como foram enviados (com o bloco de memoria que entrou
naquele turno). Parece desperdicio, mas e o que mantem o prefixo da conversa identico de uma
requisicao para a outra, e prefixo identico e o que faz o prompt caching funcionar.
"""

import json
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Turno:
    usuario: dict  # {"role": "user", "content": [...]}: o que foi enviado
    assistente: dict  # {"role": "assistant", "content": "..."}: so o texto da resposta


@dataclass
class Sessao:
    usuario: str
    id: int | None = None
    resumo: str = ""  # o que sobrou dos turnos que ja sairam da janela
    turnos: list[Turno] = field(default_factory=list)


class Sessoes:
    def __init__(self, arquivo: str | Path) -> None:
        Path(arquivo).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(arquivo)
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS sessoes (id INTEGER PRIMARY KEY, usuario TEXT, resumo TEXT, turnos TEXT)"
        )

    def nova(self, usuario: str) -> Sessao:
        return Sessao(usuario)

    def ultima(self, usuario: str) -> Sessao | None:
        linha = self._db.execute(
            "SELECT id, resumo, turnos FROM sessoes WHERE usuario = ? ORDER BY id DESC LIMIT 1", (usuario,)
        ).fetchone()
        if linha is None:
            return None
        turnos = [Turno(**t) for t in json.loads(linha[2])]
        return Sessao(usuario, linha[0], linha[1], turnos)

    def salvar(self, sessao: Sessao) -> None:
        turnos = json.dumps([t.__dict__ for t in sessao.turnos], ensure_ascii=False)
        with self._db:
            if sessao.id is None:
                cursor = self._db.execute(
                    "INSERT INTO sessoes (usuario, resumo, turnos) VALUES (?, ?, ?)",
                    (sessao.usuario, sessao.resumo, turnos),
                )
                sessao.id = cursor.lastrowid
            else:
                self._db.execute(
                    "UPDATE sessoes SET resumo = ?, turnos = ? WHERE id = ?", (sessao.resumo, turnos, sessao.id)
                )
