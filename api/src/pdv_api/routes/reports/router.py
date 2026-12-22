from datetime import date, datetime, time, timedelta
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import extract, func, select
from sqlalchemy.orm import Session

from pdv_api.config.env import StoreTimezone
from pdv_api.database import DatabaseEngine
from pdv_api.errors import ErrorCode, error_responses
from pdv_api.models import Payment, PaymentMethod, Product, Sale, SaleItem
from pdv_api.routes.reports.schemas import (
    DailyReportResponse,
    ReportHourResponse,
    ReportProductResponse,
)

router = APIRouter(prefix="/reports", tags=["reports"])

TOP_PRODUCTS = 10


@router.get(
    "/daily",
    operation_id="getDailyReport",
    summary="Relatório do dia",
    description=(
        "Soma as vendas de um dia, de todos os caixas. O dia começa e termina à meia-noite no "
        "fuso da loja. Sem `date`, usa o dia de hoje."
    ),
    responses=error_responses(
        ErrorCode.PERMISSION_DENIED, ErrorCode.VALIDATION_ERROR, ErrorCode.DATABASE_UNAVAILABLE
    ),
)
def get_daily_report(
    engine: DatabaseEngine,
    timezone: StoreTimezone,
    # Limites folgados: nos extremos do calendário, somar um dia ou trocar o fuso estoura.
    day: Annotated[
        date | None, Query(alias="date", ge=date(2000, 1, 1), le=date(2100, 1, 1))
    ] = None,
) -> DailyReportResponse:
    if day is None:
        day = datetime.now(timezone).date()
    # O banco guarda em UTC. A venda das 22h em São Paulo já é do dia seguinte em UTC, então os
    # limites são calculados no fuso da loja. Fim aberto (<): a meia-noite é do dia seguinte.
    start = datetime.combine(day, time.min, timezone)
    end = datetime.combine(day + timedelta(days=1), time.min, timezone)
    in_day = (Sale.created_at >= start, Sale.created_at < end)

    # Sem isso, uma venda no meio das consultas entraria no total e não nos pagamentos.
    snapshot = engine.execution_options(isolation_level="REPEATABLE READ")
    with Session(snapshot) as session:
        sales_count, total_cents, change_cents = session.execute(
            select(
                func.count(),
                func.coalesce(func.sum(Sale.total_cents), 0),
                func.coalesce(func.sum(Sale.change_cents), 0),
            ).where(*in_day)
        ).one()
        paid = {
            method: int(amount)
            for method, amount in session.execute(
                select(Payment.method, func.sum(Payment.amount_cents))
                .join(Sale, Payment.sale_id == Sale.id)
                .where(*in_day)
                .group_by(Payment.method)
            )
        }
        hour = extract("hour", func.timezone(timezone.key, Sale.created_at)).label("sale_hour")
        hours = [
            ReportHourResponse(hour=int(sale_hour), sales_count=count, total_cents=int(total))
            for sale_hour, count, total in session.execute(
                select(hour, func.count(), func.sum(Sale.total_cents))
                .where(*in_day)
                # Pelo nome da coluna: repetir a expressão mandaria o fuso em outro parâmetro, e o
                # Postgres não a reconheceria como a mesma.
                .group_by("sale_hour")
                .order_by("sale_hour")
            )
        ]
        product_total = func.sum(SaleItem.total_cents)
        top_products = [
            ReportProductResponse(
                product_id=product_id,
                product_name=name,
                quantity=int(quantity),
                total_cents=int(total),
            )
            for product_id, name, quantity, total in session.execute(
                select(Product.id, Product.name, func.sum(SaleItem.quantity), product_total)
                .join(SaleItem, SaleItem.product_id == Product.id)
                .join(Sale, SaleItem.sale_id == Sale.id)
                .where(*in_day)
                .group_by(Product.id)
                .order_by(product_total.desc(), Product.id)
                .limit(TOP_PRODUCTS)
            )
        ]

    return DailyReportResponse(
        date=day,
        sales_count=sales_count,
        total_cents=int(total_cents),
        # O troco sai sempre da gaveta.
        cash_sales_cents=paid.get(PaymentMethod.CASH, 0) - int(change_cents),
        simulated_card_sales_cents=paid.get(PaymentMethod.SIMULATED_CARD, 0),
        simulated_pix_sales_cents=paid.get(PaymentMethod.SIMULATED_PIX, 0),
        hours=hours,
        top_products=top_products,
    )
