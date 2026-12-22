from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from pdv_api.idempotency import WriteRequest
from pdv_api.routes.common import MAX_INTEGER

ProductCode = Annotated[
    str,
    StringConstraints(pattern=r"^[0-9A-Z-]{1,32}$"),
    Field(description="Código de barras ou código interno. Único.", examples=["7891000100103"]),
]
# Sem caracteres de controle: o Postgres recusa o \x00, e os outros não fazem sentido aqui.
ProductName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=120, pattern=r"^[^\x00-\x1f]*$"
    ),
    Field(examples=["Café espresso"]),
]
Reason = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=3, max_length=200, pattern=r"^[^\x00-\x1f]*$"
    ),
    Field(description="Por que o estoque mudou.", examples=["Compra do fornecedor"]),
]
PriceCents = Annotated[
    int, Field(strict=True, ge=1, le=99_999_999, description="Em centavos.", examples=[650])
]


class CreateProductRequest(WriteRequest):
    model_config = ConfigDict(extra="forbid")

    code: ProductCode
    name: ProductName
    price_cents: PriceCents


class UpdateProductRequest(WriteRequest):
    model_config = ConfigDict(extra="forbid")

    expected_version: int = Field(
        strict=True, ge=1, le=MAX_INTEGER, description="A `version` que o cliente leu."
    )
    code: ProductCode
    name: ProductName
    price_cents: PriceCents
    active: bool = Field(strict=True)


class ProductResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: int
    code: str
    name: str
    price_cents: int
    active: bool
    stock_quantity: int
    version: int
    created_at: datetime
    updated_at: datetime


class ProductListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[ProductResponse]
    total: int = Field(description="Quantos produtos atendem ao filtro, em todas as páginas.")


class CreateStockMovementRequest(WriteRequest):
    model_config = ConfigDict(extra="forbid")

    quantity_change: int = Field(
        strict=True,
        ge=-1_000_000,
        le=1_000_000,
        description="Unidades. Positivo entra, negativo sai. Zero não é aceito.",
        examples=[24],
    )
    reason: Reason

    @field_validator("quantity_change")
    @classmethod
    def reject_zero(cls, value: int) -> int:
        if value == 0:
            raise ValueError("não pode ser zero")
        return value


class StockMovementResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: int
    product_id: int
    quantity_change: int
    stock_after: int = Field(description="Saldo do produto logo depois deste movimento.")
    reason: str
    # Com valor padrão porque o run_once relê respostas gravadas antes de o campo existir.
    sale_id: int | None = Field(
        default=None, description="A venda que tirou o item. Nulo se foi manual."
    )
    created_by_name: str | None = Field(
        default=None, description="Quem fez. Nulo se foi antes de o login existir."
    )
    created_at: datetime


class StockMovementListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[StockMovementResponse]
    total: int
