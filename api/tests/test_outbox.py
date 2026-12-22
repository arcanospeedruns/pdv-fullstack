import json
from collections.abc import Iterator
from uuid import UUID

import pika
import pytest
from actions import create_product, open_cash, sell
from conftest import API_DIR
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session
from testcontainers.core.container import DockerContainer
from testcontainers.core.wait_strategies import LogMessageWaitStrategy

from pdv_api.models import OutboxEvent
from pdv_api.publisher import EXCHANGE, EventPublisher, PublishError, publish_next

CONTRACT_FILE = API_DIR.parent / "contracts" / "sale.finished.json"


@pytest.fixture(scope="module")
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
def connection(rabbitmq_url: str) -> Iterator[pika.Connection]:
    with pika.Connection(pika.URLParameters(rabbitmq_url)) as connection:
        yield connection


def events_of(engine: Engine) -> list[OutboxEvent]:
    with Session(engine) as session:
        return list(session.scalars(select(OutboxEvent).order_by(OutboxEvent.id)))


def sell_coffee(client: TestClient, *, sales: int = 1) -> None:
    product_id = create_product(client)
    cash_session_id = open_cash(client).json()["id"]
    for _ in range(sales):
        assert sell(client, cash_session_id, {product_id: 1}, 650).status_code == 201


def test_sale_writes_the_event_of_the_contract(client: TestClient, engine: Engine) -> None:
    """O serviço de recibos testa a leitura deste mesmo arquivo: se um lado mudar, um teste cai."""
    coffee = create_product(client, "CAFE", price_cents=650)
    juice = create_product(client, "SUCO", price_cents=1200)
    cash_session_id = open_cash(client).json()["id"]
    sale = sell(
        client,
        cash_session_id,
        {coffee: 2, juice: 1},
        2500,
        [("SIMULATED_CARD", 1200), ("CASH", 2000)],
    ).json()

    [event] = events_of(engine)

    contract = json.loads(CONTRACT_FILE.read_text(encoding="utf-8"))
    changes = {"event_id": str(event.event_id), "occurred_at": sale["created_at"]}
    assert event.payload == contract | changes
    assert event.type == contract["type"]
    assert event.published_at is None


def test_refused_sale_leaves_no_event(client: TestClient, engine: Engine) -> None:
    product_id = create_product(client, stock=1)
    cash_session_id = open_cash(client).json()["id"]

    assert sell(client, cash_session_id, {product_id: 2}, 1300).status_code == 409

    assert events_of(engine) == []


def test_repeated_request_writes_one_event(client: TestClient, engine: Engine) -> None:
    product_id = create_product(client)
    cash_session_id = open_cash(client).json()["id"]
    request_id = "0b8e4c0c-6a6e-4d2b-8a51-0d1d6e3f7a01"

    for _ in range(2):
        sell(client, cash_session_id, {product_id: 1}, 650, request_id=request_id)

    assert len(events_of(engine)) == 1


def test_publishes_in_order_and_only_once(client: TestClient, engine: Engine) -> None:
    sell_coffee(client, sales=2)
    published: list[UUID] = []

    while publish_next(engine, lambda event: published.append(event.event_id)):
        pass

    events = events_of(engine)
    assert len(events) == 2
    assert published == [event.event_id for event in events]
    assert all(event.published_at is not None for event in events)


def test_failed_publish_keeps_the_event(client: TestClient, engine: Engine) -> None:
    """Cobre também a queda depois do envio e antes do commit: o mesmo evento sai de novo."""
    sell_coffee(client)
    attempts: list[UUID] = []

    def fail(event: OutboxEvent) -> None:
        attempts.append(event.event_id)
        raise PublishError("queda simulada")

    with pytest.raises(PublishError):
        publish_next(engine, fail)
    assert publish_next(engine, lambda event: attempts.append(event.event_id))

    assert attempts[0] == attempts[1]


def test_two_publishers_never_take_the_same_event(client: TestClient, engine: Engine) -> None:
    sell_coffee(client, sales=2)
    published: list[UUID] = []

    def publish_with_other_running(event: OutboxEvent) -> None:
        # Enquanto este evento está travado, o outro publicador pega o seguinte.
        assert publish_next(engine, lambda other: published.append(other.event_id))
        published.append(event.event_id)

    publish_next(engine, publish_with_other_running)

    assert len(set(published)) == 2


def test_message_arrives_in_the_queue(
    client: TestClient, engine: Engine, connection: pika.Connection
) -> None:
    sell_coffee(client)
    publisher = EventPublisher(connection)
    channel = connection.channel()
    channel.queue_declare("teste", exclusive=True)
    channel.queue_bind("teste", EXCHANGE, "sale.finished")

    assert publish_next(engine, publisher.publish)

    _method, properties, body = channel.basic_get("teste", auto_ack=True)
    [event] = events_of(engine)
    assert json.loads(body) == event.payload  # type: ignore[arg-type]
    assert properties.message_id == str(event.event_id)  # type: ignore[attr-defined]
    assert properties.delivery_mode == pika.DeliveryMode.Persistent.value  # type: ignore[attr-defined]


def test_without_a_queue_the_event_stays_in_the_outbox(
    client: TestClient, engine: Engine, connection: pika.Connection
) -> None:
    """Se o serviço de recibos nunca subiu, a fila dele não existe. Nada pode se perder."""
    sell_coffee(client)
    publisher = EventPublisher(connection)

    with pytest.raises(PublishError, match="sem fila de destino"):
        publish_next(engine, publisher.publish)

    assert events_of(engine)[0].published_at is None
