"""Lê a fila numa thread própria e grava os recibos.

A mensagem só é confirmada (ack) depois do commit no SQLite. Se o serviço cair no meio, o RabbitMQ
entrega de novo, e o `save` reconhece a repetição.
"""

import logging
import threading
from zoneinfo import ZoneInfo

import pika
from pika.adapters.thread_safe_connection import Channel
from pika.exceptions import AMQPError
from pydantic import ValidationError

from pdv_receipts.events import SaleFinished
from pdv_receipts.receipt import render_receipt
from pdv_receipts.store import ReceiptConflictError, ReceiptStore

logger = logging.getLogger(__name__)

EXCHANGE = "pdv.events"
QUEUE = "receipts"
DEAD_QUEUE = "receipts.dead"
ROUTING_KEY = "sale.finished"
RECONNECT_SECONDS = 5
MAX_RETRIES = 5


class ReceiptConsumer:
    def __init__(
        self, url: str, store: ReceiptStore, timezone: ZoneInfo, *, retry_delay_ms: int = 5_000
    ) -> None:
        self._url = url
        self._store = store
        self._timezone = timezone
        self._retry_delay_ms = retry_delay_ms
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="consumer", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=15)

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                with pika.Connection(pika.URLParameters(self._url)) as connection:
                    self._consume(connection)
            # O OSError inclui o TimeoutError.
            except (AMQPError, OSError) as error:
                logger.warning("sem fila, tenta de novo: %s", type(error).__name__)
            self._stop.wait(RECONNECT_SECONDS)

    def _consume(self, connection: pika.Connection) -> None:
        """Volta quando a conexão cai, a fila é apagada ou o serviço vai desligar."""
        channel = connection.channel()
        declare_queues(channel, self._retry_delay_ms)
        channel.basic_qos(prefetch_count=10)
        cancelled = threading.Event()
        channel.add_on_cancel_callback(lambda *_: cancelled.set())
        channel.basic_consume(QUEUE, self._on_message)
        logger.info("ligado à fila")
        while channel.is_open and not cancelled.is_set():
            if self._stop.wait(0.5):
                return
        logger.warning("a fila parou de entregar, liga de novo")

    def _on_message(
        self,
        channel: Channel,
        method: pika.spec.Basic.Deliver,
        _properties: pika.BasicProperties,
        body: bytes,
    ) -> None:
        """Toda mensagem termina em ack ou reject. Sem um dos dois, ela ficaria presa."""
        tag = method.delivery_tag
        assert tag is not None  # toda entrega tem número: o None é só do tipo do pika
        try:
            sale = SaleFinished.model_validate_json(body)
            is_new = self._store.save(
                sale.sale_id, sale.event_id, render_receipt(sale, self._timezone)
            )
        except ValidationError as error:
            # Só o nome dos campos: o conteúdo da venda não vai para o log.
            fields = sorted({".".join(map(str, item["loc"])) for item in error.errors()})
            logger.error("mensagem inválida, vai para %s: campos=%s", DEAD_QUEUE, fields)
            channel.basic_reject(tag, requeue=False)
        except ReceiptConflictError as error:
            logger.error("recibo de outro evento já existe, vai para %s: %s", DEAD_QUEUE, error)
            channel.basic_reject(tag, requeue=False)
        except Exception:
            # Disco cheio, arquivo travado: pode passar. A fila espera, entrega de novo e desiste
            # depois de MAX_RETRIES.
            logger.exception("falhou, a fila entrega de novo")
            channel.basic_reject(tag, requeue=True)
        else:
            channel.basic_ack(tag)
            logger.info(
                "recibo %s sale_id=%d event_id=%s",
                "gravado" if is_new else "repetido, ignorado",
                sale.sale_id,
                sale.event_id,
            )


def declare_queues(channel: Channel, retry_delay_ms: int) -> None:
    """Cria a fila e a dead-letter, se ainda não existem.

    Os argumentos de uma fila não mudam depois de criada: para trocar um, apagar a fila antes.
    """
    channel.exchange_declare(EXCHANGE, exchange_type="topic", durable=True)
    channel.queue_declare(DEAD_QUEUE, durable=True, arguments={"x-queue-type": "quorum"})
    channel.queue_declare(
        QUEUE,
        durable=True,
        arguments={
            "x-queue-type": "quorum",
            # Cada reject com requeue conta uma falha, e a espera cresce a cada uma.
            "x-delivery-limit": MAX_RETRIES,
            "x-delayed-retry-type": "failed",
            "x-delayed-retry-min": retry_delay_ms,
            "x-delayed-retry-max": retry_delay_ms * MAX_RETRIES,
            # O exchange "" entrega direto na fila com o nome da routing key.
            "x-dead-letter-exchange": "",
            "x-dead-letter-routing-key": DEAD_QUEUE,
            # Só tira a mensagem daqui depois que a dead-letter confirmou. Exige reject-publish.
            "x-dead-letter-strategy": "at-least-once",
            "x-overflow": "reject-publish",
        },
    )
    channel.queue_bind(QUEUE, EXCHANGE, ROUTING_KEY)
