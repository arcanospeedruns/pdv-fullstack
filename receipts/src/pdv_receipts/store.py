import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from uuid import UUID

# Em ordem. Uma mudança nova entra no fim da lista, e as que já rodaram não são editadas.
MIGRATIONS = [
    """
    CREATE TABLE receipts (
        sale_id    INTEGER PRIMARY KEY,
        event_id   TEXT NOT NULL UNIQUE,
        text       TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
    ) STRICT
    """,
]


class ReceiptConflictError(Exception):
    """Já existe recibo desta venda, vindo de outro evento. Tentar de novo não resolve."""


@dataclass(frozen=True)
class Receipt:
    sale_id: int
    text: str
    created_at: datetime


class ReceiptStore:
    """Os recibos, num arquivo SQLite que só este serviço usa."""

    def __init__(self, path: Path) -> None:
        self._path = path

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        # Uma conexão por operação: abrir o arquivo é barato, e a fila e as rotas usam threads
        # diferentes. timeout: espera a outra escrita terminar em vez de falhar na hora.
        connection = sqlite3.connect(self._path, timeout=5)
        try:
            with connection:  # commit no fim, rollback se der erro
                yield connection
        finally:
            connection.close()

    def migrate(self) -> None:
        """Atualiza as tabelas na partida.

        A API faz isso num serviço separado porque várias cópias dela dividem o mesmo banco. Este
        arquivo tem um dono só.
        """
        with self._connect() as connection:
            # WAL: consultar um recibo não espera outro ser gravado.
            connection.execute("PRAGMA journal_mode = WAL")
            [version] = connection.execute("PRAGMA user_version").fetchone()
            for number, sql in enumerate(MIGRATIONS[version:], start=version + 1):
                connection.execute("BEGIN")
                connection.execute(sql)
                connection.execute(f"PRAGMA user_version = {number}")
                connection.commit()

    def save(self, sale_id: int, event_id: UUID, text: str) -> bool:
        """Grava o recibo. Devolve False se este evento já tinha sido gravado."""
        with self._connect() as connection:
            inserted = connection.execute(
                "INSERT INTO receipts (sale_id, event_id, text) VALUES (?, ?, ?)"
                " ON CONFLICT DO NOTHING",
                (sale_id, str(event_id), text),
            )
            if inserted.rowcount == 1:
                return True
            same = connection.execute(
                "SELECT 1 FROM receipts WHERE sale_id = ? AND event_id = ?",
                (sale_id, str(event_id)),
            ).fetchone()
            if same is None:
                raise ReceiptConflictError(f"venda {sale_id}")
            return False

    def find(self, sale_id: int) -> Receipt | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT sale_id, text, created_at FROM receipts WHERE sale_id = ?", (sale_id,)
            ).fetchone()
        if row is None:
            return None
        return Receipt(sale_id=row[0], text=row[1], created_at=datetime.fromisoformat(row[2]))

    def ping(self) -> None:
        with self._connect() as connection:
            connection.execute("SELECT count(*) FROM receipts WHERE sale_id = 0")
