from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict


class PaymentMethod(StrEnum):
    CASH = "CASH"
    SIMULATED_CARD = "SIMULATED_CARD"
    SIMULATED_PIX = "SIMULATED_PIX"


class EventItem(BaseModel):
    product_name: str
    quantity: int
    unit_price_cents: int
    total_cents: int


class EventPayment(BaseModel):
    method: PaymentMethod
    amount_cents: int


class SaleFinished(BaseModel):
    """A parte do evento que o recibo usa. Exemplo inteiro em contracts/sale.finished.json.

    extra="ignore", ao contrário das rotas: a API pode pôr um campo novo no evento sem parar este
    serviço.
    """

    model_config = ConfigDict(extra="ignore")

    event_id: UUID
    type: Literal["sale.finished"]
    occurred_at: AwareDatetime
    sale_id: int
    register_number: int
    total_cents: int
    change_cents: int
    items: list[EventItem]
    payments: list[EventPayment]
