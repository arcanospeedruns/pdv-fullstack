import pytest
from alembic import command
from alembic.config import Config
from conftest import API_DIR
from pydantic import PostgresDsn


def test_models_match_migrations(
    database_url: PostgresDsn, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Falha se alguém mudar um modelo e esquecer de criar a migração."""
    monkeypatch.setenv("DATABASE_URL", str(database_url))

    command.check(Config(API_DIR / "alembic.ini"))
