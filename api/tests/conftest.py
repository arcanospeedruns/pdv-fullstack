from collections.abc import Iterator
from pathlib import Path

import pytest
from actions import create_first_manager, create_user, login
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import PostgresDsn
from sqlalchemy import Engine, create_engine, text
from testcontainers.community.postgres import PostgresContainer

from pdv_api.app import create_app
from pdv_api.config.env import Env
from pdv_api.models import Base

API_DIR = Path(__file__).parent.parent
BASE_URL = "https://testserver"


@pytest.fixture(scope="session")
def database_url() -> Iterator[PostgresDsn]:
    """Postgres de verdade, descartável, na mesma versão do compose.yaml."""
    with PostgresContainer("postgres:18", driver="psycopg") as postgres:
        url = postgres.get_connection_url()
        with pytest.MonkeyPatch.context() as monkeypatch:
            monkeypatch.setenv("DATABASE_URL", url)
            # As tabelas vêm das migrações, como em produção, e não de Base.metadata.create_all.
            command.upgrade(Config(API_DIR / "alembic.ini"), "head")
        yield PostgresDsn(url)


@pytest.fixture
def engine(database_url: PostgresDsn) -> Iterator[Engine]:
    """Acesso direto ao banco, com as tabelas vazias no começo de cada teste."""
    engine = create_engine(str(database_url))
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY"))
    yield engine
    engine.dispose()


@pytest.fixture
def app(database_url: PostgresDsn, engine: Engine) -> FastAPI:
    return create_app(Env(database_url=database_url))


@pytest.fixture
def anonymous(app: FastAPI) -> Iterator[TestClient]:
    """Sem login. Em https porque o cookie é Secure e não voltaria num endereço http."""
    with TestClient(app, base_url=BASE_URL) as test_client:
        yield test_client


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    """Logado como gerente, que pode tudo."""
    with TestClient(app, base_url=BASE_URL) as test_client:
        create_first_manager(test_client)
        login(test_client, "gerente")
        yield test_client


@pytest.fixture
def cashier(app: FastAPI, client: TestClient) -> Iterator[TestClient]:
    """Logado como operador de caixa, na mesma API do `client`."""
    create_user(client, "ana")
    with TestClient(app, base_url=BASE_URL) as test_client:
        login(test_client, "ana")
        yield test_client


@pytest.fixture
def client_without_database() -> Iterator[TestClient]:
    # Porta 1: nada escuta nela, então a conexão é recusada como se o banco tivesse caído.
    env = Env(database_url=PostgresDsn("postgresql+psycopg://pdv:pdv@127.0.0.1:1/pdv"))
    with TestClient(create_app(env), base_url=BASE_URL) as test_client:
        yield test_client
