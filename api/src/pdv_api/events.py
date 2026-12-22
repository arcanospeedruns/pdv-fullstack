from datetime import datetime
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from pdv_api.models import OutboxEvent, PaymentMethod, Sale


class EventItem(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    product_id: int
    product_name: str
    quantity: int
    unit_price_cents: int
    total_cents: int


class EventPayment(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    method: PaymentMethod
    amount_cents: int


class SaleFinished(BaseModel):
    """Contrato com quem lê a fila. Exemplo em contracts/sale.finished.json.

    Leva a venda inteira: quem recebe não precisa perguntar nada à API, que pode estar fora do ar.
    Campo novo pode entrar. Tirar ou renomear um campo quebra quem já lê: criar outro tipo.
    """

    model_config = ConfigDict(extra="forbid")

    event_id: UUID
    type: Literal["sale.finished"] = "sale.finished"
    occurred_at: datetime
    sale_id: int
    register_number: int
    total_cents: int
    change_cents: int
    items: list[EventItem]
    payments: list[EventPayment]


def add_sale_finished(session: Session, sale: Sale, register_number: int) -> None:
    """Põe o evento na outbox. Quem chama está na transação que grava a venda."""
    event = SaleFinished(
        event_id=uuid4(),
        occurred_at=sale.created_at,
        sale_id=sale.id,
        register_number=register_number,
        total_cents=sale.total_cents,
        change_cents=sale.change_cents,
        items=[EventItem.model_validate(item) for item in sale.items],
        payments=[EventPayment.model_validate(payment) for payment in sale.payments],
    )
    session.add(
        OutboxEvent(event_id=event.event_id, type=event.type, payload=event.model_dump(mode="json"))
    )
