"""Contra um RabbitMQ de verdade: retry e dead-letter são regras da fila, não do Python."""

import json
import sqlite3
import time
from collections.abc import Callable, Iterator
from typing import Any
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pika
import pytest
from pika.adapters.thread_safe_connection import Channel

from pdv_receipts.consumer import (
    DEAD_QUEUE,
    EXCHANGE,
    MAX_RETRIES,
    QUEUE,
    ROUTING_KEY,
    ReceiptConsumer,
    declare_queues,
)
from pdv_receipts.store import ReceiptStore

RETRY_DELAY_MS = 100


@pytest.fixture
def channel(rabbitmq_url: str) -> Iterator[Channel]:
    """Canal do teste, com as filas recriadas e vazias."""
    with pika.Connection(pika.URLParameters(rabbitmq_url)) as connection:
        channel = connection.channel()
        channel.queue_delete(QUEUE)
        channel.queue_delete(DEAD_QUEUE)
        declare_queues(channel, RETRY_DELAY_MS)
        yield channel


@pytest.fixture
def start(rabbitmq_url: str, channel: Channel) -> Iterator[Callable[[ReceiptStore], None]]:
    consumers: list[ReceiptConsumer] = []

    def start_consumer(store: ReceiptStore) -> None:
        consumer = ReceiptConsumer(
            rabbitmq_url, store, ZoneInfo("America/Sao_Paulo"), retry_delay_ms=RETRY_DELAY_MS
        )
        consumers.append(consumer)
        consumer.start()

    yield start_consumer
    for consumer in consumers:
        consumer.stop()


def send(channel: Channel, body: bytes) -> None:
    channel.basic_publish(
        EXCHANGE, ROUTING_KEY, body, pika.BasicProperties(delivery_mode=2), mandatory=True
    )


def encode(event: dict[str, Any]) -> bytes:
    return json.dumps(event).encode()


def wait_for[T](read: Callable[[], T | None], seconds: float = 15) -> T:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        value = read()
        if value is not None:
            return value
        time.sleep(0.05)
    raise AssertionError("não aconteceu a tempo")


def read_dead(channel: Channel) -> bytes | None:
    _method, _properties, body = channel.basic_get(DEAD_QUEUE, auto_ack=True)
    return body


class FailingStore(ReceiptStore):
    """O SQLite de verdade, mas as primeiras gravações falham como se o disco estivesse cheio."""

    failures = 0
    attempts = 0

    def save(self, sale_id: int, event_id: UUID, text: str) -> bool:
        self.attempts += 1
        if self.attempts <= self.failures:
            raise sqlite3.OperationalError("database or disk is full")
        return super().save(sale_id, event_id, text)


@pytest.fixture
def failing_store(store: ReceiptStore) -> FailingStore:
    return FailingStore(store._path)


def test_message_becomes_a_receipt(
    channel: Channel,
    start: Callable[[ReceiptStore], None],
    store: ReceiptStore,
    event: dict[str, Any],
) -> None:
    # Mandada antes de o serviço subir: a fila guarda.
    send(channel, encode(event))

    start(store)

    assert "Venda 1 " in wait_for(lambda: store.find(1)).text


def test_repeated_message_changes_nothing(
    channel: Channel,
    start: Callable[[ReceiptStore], None],
    store: ReceiptStore,
    event: dict[str, Any],
) -> None:
    start(store)
    send(channel, encode(event))
    first = wait_for(lambda: store.find(1))

    send(channel, encode(event))
    # A fila entrega em ordem: quando a venda 2 chegou, a repetição já foi tratada.
    send(channel, encode(event | {"sale_id": 2, "event_id": str(uuid4())}))
    wait_for(lambda: store.find(2))

    assert store.find(1) == first
    assert read_dead(channel) is None


def test_invalid_message_goes_to_dead_letter_without_blocking(
    channel: Channel,
    start: Callable[[ReceiptStore], None],
    store: ReceiptStore,
    event: dict[str, Any],
) -> None:
    start(store)
    send(channel, b"isto nao e json")
    send(channel, encode(event))

    assert wait_for(lambda: read_dead(channel)) == b"isto nao e json"
    wait_for(lambda: store.find(1))


def test_temporary_failure_is_retried(
    channel: Channel,
    start: Callable[[ReceiptStore], None],
    failing_store: FailingStore,
    event: dict[str, Any],
) -> None:
    failing_store.failures = 2
    start(failing_store)
    send(channel, encode(event))

    wait_for(lambda: failing_store.find(1))

    assert failing_store.attempts == 3
    assert read_dead(channel) is None


def test_gives_up_after_the_limit(
    channel: Channel,
    start: Callable[[ReceiptStore], None],
    failing_store: FailingStore,
    event: dict[str, Any],
) -> None:
    failing_store.failures = 1_000
    start(failing_store)
    send(channel, encode(event))

    dead = wait_for(lambda: read_dead(channel))

    assert json.loads(dead) == event
    # A primeira entrega e mais MAX_RETRIES.
    assert failing_store.attempts == MAX_RETRIES + 1
    assert failing_store.find(1) is None
