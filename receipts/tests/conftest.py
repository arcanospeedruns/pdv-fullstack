import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from testcontainers.core.container import DockerContainer
from testcontainers.core.wait_strategies import LogMessageWaitStrategy

from pdv_receipts.store import ReceiptStore

# O mesmo arquivo que o teste da API compara com o evento de uma venda de verdade.
CONTRACT_FILE = Path(__file__).parents[2] / "contracts" / "sale.finished.json"


@pytest.fixture(scope="session")
def rabbitmq_url() -> Iterator[str]:
    """RabbitMQ de verdade, descartável, na mesma versão do compose.yaml."""
    container = (
        DockerContainer("rabbitmq:4.4-management")
        .with_exposed_ports(5672)
        .waiting_for(LogMessageWaitStrategy("Server startup complete"))
    )
    with container:
        host, port = container.get_container_host_ip(), container.get_exposed_port(5672)
        yield f"amqp://guest:guest@{host}:{port}/%2F"


@pytest.fixture
def event() -> dict[str, Any]:
    content: dict[str, Any] = json.loads(CONTRACT_FILE.read_text(encoding="utf-8"))
    return content


@pytest.fixture
def store(tmp_path: Path) -> ReceiptStore:
    store = ReceiptStore(tmp_path / "receipts.db")
    store.migrate()
    return store
