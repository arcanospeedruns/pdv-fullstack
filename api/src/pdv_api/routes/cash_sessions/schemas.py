from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from pdv_api.idempotency import WriteRequest
from pdv_api.routes.common import MAX_INTEGER

RegisterNumber = Annotated[
    int, Field(strict=True, ge=1, le=999, description="Número do caixa na loja.", examples=[1])
]
DrawerCents = Annotated[int, Field(strict=True, ge=0, le=99_999_999_999, examples=[10000])]


class OpenCashSessionRequest(WriteRequest):
    model_config = ConfigDict(extra="forbid")

    register_number: RegisterNumber
    opening_cents: DrawerCents = Field(description="Fundo de troco, em centavos.")


class CloseCashSessionRequest(WriteRequest):
    model_config = ConfigDict(extra="forbid")

    expected_version: int = Field(
        strict=True, ge=1, le=MAX_INTEGER, description="A `version` que o cliente leu."
    )
    counted_cents: DrawerCents = Field(description="Dinheiro contado na gaveta, em centavos.")


class CashSessionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    register_number: int
    opening_cents: int
    sales_count: int
    cash_sales_cents: int = Field(description="Vendas em dinheiro, já sem o troco.")
    simulated_card_sales_cents: int
    simulated_pix_sales_cents: int
    expected_cents: int = Field(
        description="Dinheiro que deveria haver na gaveta: fundo de troco + vendas em dinheiro."
    )
    counted_cents: int | None = Field(description="Nulo enquanto o caixa está aberto.")
    difference_cents: int | None = Field(
        description="Contado menos esperado: negativo falta, positivo sobra."
    )
    version: int = Field(description="Muda a cada venda e no fechamento.")
    # Com valor padrão porque o run_once relê respostas gravadas antes de o campo existir.
    opened_by_name: str | None = Field(
        default=None, description="Quem abriu. Nulo se foi antes de o login existir."
    )
    closed_by_name: str | None = Field(default=None, description="Quem fechou.")
    opened_at: datetime
    closed_at: datetime | None = Field(description="Nulo enquanto o caixa está aberto.")


class CashSessionListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[CashSessionResponse]
    total: int
