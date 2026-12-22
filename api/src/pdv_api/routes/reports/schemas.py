import datetime

from pydantic import BaseModel, ConfigDict, Field


class ReportProductResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: int
    product_name: str = Field(description="Nome atual do cadastro.")
    quantity: int
    total_cents: int


class DailyReportResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    date: datetime.date = Field(description="O dia no fuso da loja.")
    sales_count: int
    total_cents: int
    cash_sales_cents: int = Field(description="Vendas em dinheiro, já sem o troco.")
    simulated_card_sales_cents: int
    simulated_pix_sales_cents: int
    top_products: list[ReportProductResponse] = Field(
        description="Os 10 produtos que mais venderam em valor."
    )
