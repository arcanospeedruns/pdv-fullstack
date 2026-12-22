from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from pydantic import PostgresDsn
from testcontainers.community.postgres import PostgresContainer

from pdv_api.app import create_app
from pdv_api.config.env import Env


@pytest.fixture(scope="session")
def database_url() -> Iterator[PostgresDsn]:
    """Postgres de verdade, descartável, na mesma versão do compose.yaml."""
    with PostgresContainer("postgres:18", driver="psycopg") as postgres:
        yield PostgresDsn(postgres.get_connection_url())


@pytest.fixture
def client(database_url: PostgresDsn) -> Iterator[TestClient]:
    with TestClient(create_app(Env(database_url=database_url))) as test_client:
        yield test_client


@pytest.fixture
def client_without_database() -> Iterator[TestClient]:
    # Porta 1: nada escuta nela, então a conexão é recusada como se o banco tivesse caído.
    env = Env(database_url=PostgresDsn("postgresql+psycopg://pdv:pdv@127.0.0.1:1/pdv"))
    with TestClient(create_app(env)) as test_client:
        yield test_client
