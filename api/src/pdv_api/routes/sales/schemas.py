from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator

from pdv_api.idempotency import WriteRequest
from pdv_api.models import PaymentMethod
from pdv_api.routes.common import MAX_INTEGER

AmountCents = Annotated[
    int, Field(strict=True, ge=1, le=99_999_999_999, description="Em centavos.", examples=[1300])
]


class SaleItemRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: int = Field(strict=True, ge=1, le=MAX_INTEGER)
    quantity: int = Field(strict=True, ge=1, le=1_000, examples=[2])


class PaymentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    method: PaymentMethod = Field(description="Cartão e Pix são simulados: nada é cobrado.")
    amount_cents: AmountCents = Field(
        description="O que o cliente entregou. Em dinheiro pode passar do total, e vira troco."
    )


class CreateSaleRequest(WriteRequest):
    model_config = ConfigDict(extra="forbid")

    cash_session_id: int = Field(strict=True, ge=1, le=MAX_INTEGER)
    expected_total_cents: AmountCents = Field(
        description="O total que o cliente viu. Se um preço mudou, a venda é recusada."
    )
    items: list[SaleItemRequest] = Field(min_length=1, max_length=100)
    payments: list[PaymentRequest] = Field(min_length=1, max_length=10)

    @field_validator("items")
    @classmethod
    def reject_repeated_product(cls, items: list[SaleItemRequest]) -> list[SaleItemRequest]:
        if len({item.product_id for item in items}) != len(items):
            raise ValueError("cada produto aparece uma vez, com a quantidade somada")
        return items


class SaleItemResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    product_id: int
    product_name: str = Field(description="Nome na hora da venda.")
    unit_price_cents: int = Field(description="Preço na hora da venda.")
    quantity: int
    total_cents: int


class PaymentResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    method: PaymentMethod
    amount_cents: int


class SaleResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: int
    cash_session_id: int
    total_cents: int
    change_cents: int = Field(description="Troco.")
    items: list[SaleItemResponse]
    payments: list[PaymentResponse]
    # Com valor padrão porque o run_once relê respostas gravadas antes de o campo existir.
    created_by_name: str | None = Field(
        default=None, description="Quem vendeu. Nulo se foi antes de o login existir."
    )
    created_at: datetime


class SaleListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[SaleResponse]
    total: int
