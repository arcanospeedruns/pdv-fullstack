import pytest
from pydantic import ValidationError

from pdv_api.config.env import Env


def test_missing_database_url_stops_startup(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(ValidationError, match="database_url"):
        Env()


def test_invalid_database_url_does_not_leak_password(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "mysql://pdv:senha-secreta@db/pdv")

    with pytest.raises(ValidationError) as raised:
        Env()

    assert "senha-secreta" not in str(raised.value)


def test_unknown_timezone_stops_startup(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://pdv:pdv@db/pdv")
    monkeypatch.setenv("STORE_TIMEZONE", "America/Sampa")

    with pytest.raises(ValidationError, match="store_timezone"):
        Env()
