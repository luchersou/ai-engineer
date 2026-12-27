"""Memoria de longo prazo: o que o chatbot sabe da pessoa entre conversas.

Dois tipos, guardados de jeitos diferentes porque sao usados de jeitos diferentes:

  perfil      chave -> valor (nome, cargo, filial...). Pequeno e sempre util: entra em TODA
              resposta. Atualizar e sobrescrever a chave.
  lembrancas  frases soltas ("Esta organizando o inventario de janeiro"). Podem ser muitas, e a
              maioria nao tem nada a ver com a pergunta da vez: entram so as PARECIDAS com a
              pergunta (busca vetorial, como no modulo 3).

Tudo e separado por usuario. Misturar memorias de duas pessoas e o bug mais grave deste modulo:
e vazamento de dado pessoal, nao so resposta errada.
"""

import sqlite3
from pathlib import Path

import numpy as np

# Parecida a ponto de ser a mesma lembranca (ou uma versao nova dela).
LIMIAR_DUPLICADA = 0.9


class Memoria:
    def __init__(self, arquivo: str | Path, embedder) -> None:
        """`embedder` tem .documentos(textos) e .consulta(texto), vetores normalizados (o do modulo 6)."""
        Path(arquivo).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(arquivo)
        self._embedder = embedder
        with self._db:
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS perfil (usuario TEXT, chave TEXT, valor TEXT, PRIMARY KEY (usuario, chave))"
            )
            self._db.execute("CREATE TABLE IF NOT EXISTS lembrancas (id INTEGER PRIMARY KEY, usuario TEXT, texto TEXT, vetor BLOB)")

    def perfil(self, usuario: str) -> dict[str, str]:
        linhas = self._db.execute("SELECT chave, valor FROM perfil WHERE usuario = ?", (usuario,))
        return dict(linhas.fetchall())

    def definir(self, usuario: str, chave: str, valor: str) -> None:
        with self._db:
            self._db.execute("INSERT OR REPLACE INTO perfil VALUES (?, ?, ?)", (usuario, chave, valor))

    def lembrancas(self, usuario: str) -> list[str]:
        return [t for (t,) in self._db.execute("SELECT texto FROM lembrancas WHERE usuario = ? ORDER BY id", (usuario,))]

    def esquecer(self, usuario: str) -> None:
        """Apaga tudo da pessoa. Quem guarda memoria tem que saber apagar (LGPD)."""
        with self._db:
            self._db.execute("DELETE FROM perfil WHERE usuario = ?", (usuario,))
            self._db.execute("DELETE FROM lembrancas WHERE usuario = ?", (usuario,))

    def _vetores(self, usuario: str) -> tuple[list[int], list[str], np.ndarray]:
        """ids, textos e a matriz de vetores (uma linha por lembranca) de um usuario."""
        linhas = self._db.execute("SELECT id, texto, vetor FROM lembrancas WHERE usuario = ? ORDER BY id", (usuario,)).fetchall()
        if not linhas:
            return [], [], np.zeros((0, 0), dtype=np.float32)
        matriz = np.stack([np.frombuffer(v, dtype=np.float32) for _, _, v in linhas])
        return [i for i, _, _ in linhas], [t for _, t, _ in linhas], matriz

    def _inserir(self, usuario: str, texto: str, vetor: np.ndarray) -> None:
        with self._db:
            self._db.execute(
                "INSERT INTO lembrancas (usuario, texto, vetor) VALUES (?, ?, ?)",
                (usuario, texto, np.asarray(vetor, dtype=np.float32).tobytes()),
            )

    def _atualizar(self, id_: int, texto: str, vetor: np.ndarray) -> None:
        with self._db:
            self._db.execute(
                "UPDATE lembrancas SET texto = ?, vetor = ? WHERE id = ?",
                (texto, np.asarray(vetor, dtype=np.float32).tobytes(), id_),
            )

    # --- Escrever e buscar por semelhanca -----------------------------------------------------

    def lembrar(self, usuario: str, texto: str) -> str:
        """Guarda uma lembranca sem criar duplicatas. Devolve "nova" ou "atualizada".

        Sem isso, cada conversa repete "Ana trabalha em Curitiba" com palavras um pouco diferentes,
        e em um mes a memoria tem 30 copias da mesma coisa ocupando o contexto.
        """
        vetor = self._embedder.documentos([texto])[0]
        ids, _, matriz = self._vetores(usuario)  # so deste usuario
        if ids:
            notas = matriz @ vetor  # vetores normalizados: produto escalar = cosseno
            melhor = int(np.argmax(notas))
            if notas[melhor] >= LIMIAR_DUPLICADA:
                # A versao nova ganha: "foi para a filial de Joinville" vale mais que a frase antiga.
                self._atualizar(ids[melhor], texto, vetor)
                return "atualizada"
        self._inserir(usuario, texto, vetor)
        return "nova"

    def recordar(self, usuario: str, consulta: str, k: int = 3, minimo: float = 0.3) -> list[str]:
        """Ate k lembrancas deste usuario parecidas com a consulta, da maior nota para a menor.

        Por que um minimo, e nao sempre as k melhores: toda lembranca que entra no contexto disputa
        a atencao do modelo com a pergunta. Uma sem relacao ("prefere cafe") numa pergunta sobre
        reembolso as vezes atrapalha: o modelo tenta usa-la. Melhor zero do que erradas.
        """
        ids, textos, matriz = self._vetores(usuario)
        if not ids:
            return []
        # consulta(), nao documentos(): o modelo do modulo 6 trata pergunta e passagem diferente.
        notas = matriz @ self._embedder.consulta(consulta)
        return [textos[i] for i in np.argsort(-notas)[:k] if notas[i] >= minimo]
