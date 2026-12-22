"""Processo separado da API: lê a outbox e publica na fila.

Um evento só é marcado como publicado depois que o RabbitMQ confirma que guardou a mensagem. Se o
processo cair entre a confirmação e o commit, o evento sai de novo. Por isso a entrega é "pelo menos
uma vez", e quem consome precisa ignorar repetição.
"""

import json
import logging
import time
from collections.abc import Callable
from queue import Empty, SimpleQueue

import pika
from pika.exceptions import AMQPError
from pika.spec import Basic
from sqlalchemy import Engine, func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from pdv_api.config.env import PublisherEnv
from pdv_api.database import create_database_engine
from pdv_api.models import OutboxEvent

# Nome fixo: rodando com -m, __name__ seria "__main__".
logger = logging.getLogger("pdv_api.publisher")

EXCHANGE = "pdv.events"
POLL_SECONDS = 1
RETRY_SECONDS = 5
CONFIRM_TIMEOUT_SECONDS = 10


class PublishError(Exception):
    """A fila não ficou com a mensagem, ou não deu para saber se ficou."""


class EventPublisher:
    """Publica uma mensagem por vez e espera a confirmação. Depois de um erro, criar outro."""

    def __init__(self, connection: pika.Connection) -> None:
        # O pika avisa em outra thread. A SimpleQueue traz o aviso de volta para esta.
        self._outcomes: SimpleQueue[str] = SimpleQueue()
        self._channel = connection.channel()
        self._channel.exchange_declare(EXCHANGE, exchange_type="topic", durable=True)
        self._channel.add_on_return_callback(lambda *_: self._outcomes.put("sem fila de destino"))
        self._channel.confirm_delivery(
            lambda frame: self._outcomes.put(
                "ok" if isinstance(frame.method, Basic.Ack) else "recusada"
            )
        )

    def publish(self, event: OutboxEvent) -> None:
        self._channel.basic_publish(
            EXCHANGE,
            event.type,
            json.dumps(event.payload, ensure_ascii=False).encode(),
            pika.BasicProperties(
                content_type="application/json",
                message_id=str(event.event_id),
                type=event.type,
                delivery_mode=pika.DeliveryMode.Persistent,
            ),
            # Sem fila ligada a este evento, o RabbitMQ devolve a mensagem em vez de descartar.
            mandatory=True,
        )
        try:
            outcome = self._outcomes.get(timeout=CONFIRM_TIMEOUT_SECONDS)
        except Empty:
            raise PublishError("sem confirmação") from None
        if outcome != "ok":
            raise PublishError(outcome)


def publish_next(engine: Engine, publish: Callable[[OutboxEvent], None]) -> bool:
    """Publica o evento pendente mais antigo. Devolve False se não há nenhum."""
    with Session(engine) as session, session.begin():
        event = session.scalar(
            select(OutboxEvent)
            .where(OutboxEvent.published_at.is_(None))
            .order_by(OutboxEvent.id)
            .limit(1)
            # Dois publicadores no ar pegam eventos diferentes, em vez de um esperar o outro.
            .with_for_update(skip_locked=True)
        )
        if event is None:
            return False
        publish(event)
        event.published_at = func.clock_timestamp()
        logger.info("evento publicado type=%s event_id=%s", event.type, event.event_id)
    return True


def run(env: PublisherEnv) -> None:
    engine = create_database_engine(env)
    while True:
        try:
            with pika.Connection(pika.URLParameters(str(env.rabbitmq_url))) as connection:
                publisher = EventPublisher(connection)
                logger.info("ligado à fila")
                while connection.is_open:
                    if not publish_next(engine, publisher.publish):
                        time.sleep(POLL_SECONDS)
        # Fila ou banco fora do ar: os eventos continuam na outbox. O OSError inclui o TimeoutError.
        except (AMQPError, PublishError, OSError, OperationalError) as error:
            logger.warning("não publicou, tenta de novo: %s", describe(error))
            time.sleep(RETRY_SECONDS)


def describe(error: Exception) -> str:
    # O texto dos erros do banco e da conexão pode trazer endereço e usuário.
    return str(error) if isinstance(error, PublishError) else type(error).__name__


def main() -> None:
    env = PublisherEnv()
    logging.basicConfig(
        level=env.log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s"
    )
    # O pika registra cada tentativa de conexão, com o erro inteiro. O aviso acima já basta.
    logging.getLogger("pika").setLevel(logging.CRITICAL)
    run(env)


if __name__ == "__main__":
    main()
