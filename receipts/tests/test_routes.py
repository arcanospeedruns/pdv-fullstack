from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import AmqpDsn, ValidationError

from pdv_receipts.app import create_app
from pdv_receipts.env import Env
from pdv_receipts.store import ReceiptStore


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    # Porta 1: nada escuta nela. As rotas têm que funcionar com a fila fora do ar.
    env = Env(
        rabbitmq_url=AmqpDsn("amqp://pdv:pdv@127.0.0.1:1"), database_path=tmp_path / "receipts.db"
    )
    with TestClient(create_app(env)) as test_client:
        yield test_client


def test_reads_a_receipt_without_the_queue(client: TestClient, store: ReceiptStore) -> None:
    store.save(31, uuid4(), "recibo")

    response = client.get("/receipts/31")

    assert response.status_code == 200
    assert response.json()["text"] == "recibo"
    assert client.get("/health/ready").status_code == 200


def test_receipt_not_ready(client: TestClient) -> None:
    response = client.get("/receipts/31")

    assert response.status_code == 404
    assert response.json()["code"] == "RECEIPT_NOT_FOUND"


def test_invalid_sale_id(client: TestClient) -> None:
    response = client.get("/receipts/0")

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_ready_fails_without_the_table(client: TestClient, tmp_path: Path) -> None:
    for file in tmp_path.glob("receipts.db*"):
        file.unlink()

    assert client.get("/health/live").status_code == 200
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json()["code"] == "DATABASE_UNAVAILABLE"


def test_invalid_rabbitmq_url_does_not_leak_password(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RABBITMQ_URL", "http://pdv:senha-secreta@fila")
    monkeypatch.setenv("DATABASE_PATH", "receipts.db")

    with pytest.raises(ValidationError) as raised:
        Env()

    assert "senha-secreta" not in str(raised.value)
