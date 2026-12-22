from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session, selectinload

from pdv_api.auth import CurrentUser, require_manager
from pdv_api.database import DatabaseEngine
from pdv_api.errors import AppError, ErrorCode, error_responses
from pdv_api.events import add_sale_finished
from pdv_api.idempotency import run_once
from pdv_api.models import Payment, PaymentMethod, Product, Sale, SaleItem
from pdv_api.routes.cash_sessions.router import lock_open_cash_session
from pdv_api.routes.common import MAX_INTEGER, Limit, Offset
from pdv_api.routes.sales.schemas import (
    CreateSaleRequest,
    PaymentRequest,
    SaleItemRequest,
    SaleListResponse,
    SaleResponse,
)
from pdv_api.stock import change_stock

router = APIRouter(prefix="/sales", tags=["sales"])

# sales.id é bigint, mas o contrato fica no limite de inteiro exato do JavaScript.
SaleId = Annotated[int, Path(ge=1, le=9_007_199_254_740_991)]


@router.post(
    "",
    status_code=201,
    operation_id="createSale",
    summary="Finalizar venda",
    description=(
        "Grava a venda, os itens e os pagamentos e baixa o estoque, tudo ou nada. O preço vem "
        "do cadastro, não do cliente. Pagamentos em cartão e Pix são simulados. O recibo é gerado "
        "depois, por outro serviço."
    ),
    responses=error_responses(
        ErrorCode.CASH_SESSION_NOT_FOUND,
        ErrorCode.CASH_SESSION_CLOSED,
        ErrorCode.PRODUCT_NOT_FOUND,
        ErrorCode.PRODUCT_INACTIVE,
        ErrorCode.INSUFFICIENT_STOCK,
        ErrorCode.SALE_TOTAL_CHANGED,
        ErrorCode.PAYMENT_INSUFFICIENT,
        ErrorCode.CHANGE_EXCEEDS_CASH,
        ErrorCode.CROSS_ORIGIN_REQUEST,
        ErrorCode.REQUEST_ID_REUSED,
        ErrorCode.VALIDATION_ERROR,
        ErrorCode.DATABASE_UNAVAILABLE,
    ),
)
def create_sale(body: CreateSaleRequest, engine: DatabaseEngine, user: CurrentUser) -> SaleResponse:
    def write(session: Session) -> SaleResponse:
        # Ordem das travas, igual em toda venda: primeiro o caixa, depois os produtos por id.
        cash_session = lock_open_cash_session(session, body.cash_session_id)
        products = _lock_products(session, body.items)

        items = [_build_item(products[item.product_id], item.quantity) for item in body.items]
        total_cents = sum(item.total_cents for item in items)
        if total_cents != body.expected_total_cents:
            raise AppError(
                ErrorCode.SALE_TOTAL_CHANGED,
                f"O total agora é {total_cents} centavos. Confira os preços com o cliente.",
            )

        sale = Sale(
            cash_session_id=cash_session.id,
            created_by_id=user.id,
            total_cents=total_cents,
            change_cents=_calculate_change(total_cents, body.payments),
            items=items,
            payments=[
                Payment(method=payment.method, amount_cents=payment.amount_cents)
                for payment in body.payments
            ],
        )
        session.add(sale)
        session.flush()  # gera o id da venda, usado no movimento de estoque

        for item in body.items:
            change_stock(
                session,
                products[item.product_id],
                -item.quantity,
                f"Venda {sale.id}",
                user_id=user.id,
                sale_id=sale.id,
            )
        cash_session.version += 1
        # Mesma transação da venda: ou os dois são gravados, ou nenhum.
        add_sale_finished(session, sale, cash_session.register_number)
        session.flush()
        return SaleResponse.model_validate(sale)

    return run_once(engine, "createSale", body, SaleResponse, write)


@router.get(
    "",
    operation_id="listSales",
    summary="Listar vendas",
    description="Da mais nova para a mais antiga, com itens e pagamentos.",
    dependencies=[Depends(require_manager)],
    responses=error_responses(
        ErrorCode.PERMISSION_DENIED, ErrorCode.VALIDATION_ERROR, ErrorCode.DATABASE_UNAVAILABLE
    ),
)
def list_sales(
    engine: DatabaseEngine,
    cash_session_id: Annotated[int | None, Query(ge=1, le=MAX_INTEGER)] = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> SaleListResponse:
    filters: list[ColumnElement[bool]] = []
    if cash_session_id is not None:
        filters.append(Sale.cash_session_id == cash_session_id)

    with Session(engine) as session:
        total = session.scalar(select(func.count()).select_from(Sale).where(*filters)) or 0
        sales = session.scalars(
            select(Sale)
            .where(*filters)
            # Busca os itens e pagamentos de todas de uma vez, e não uma consulta por venda.
            .options(
                selectinload(Sale.items), selectinload(Sale.payments), selectinload(Sale.created_by)
            )
            .order_by(Sale.id.desc())
            .limit(limit)
            .offset(offset)
        )
        items = [SaleResponse.model_validate(sale) for sale in sales]
    return SaleListResponse(items=items, total=total)


@router.get(
    "/{sale_id}",
    operation_id="getSale",
    summary="Consultar venda",
    description="Devolve a venda com os nomes e preços da hora em que foi feita.",
    dependencies=[Depends(require_manager)],
    responses=error_responses(
        ErrorCode.PERMISSION_DENIED,
        ErrorCode.SALE_NOT_FOUND,
        ErrorCode.VALIDATION_ERROR,
        ErrorCode.DATABASE_UNAVAILABLE,
    ),
)
def get_sale(sale_id: SaleId, engine: DatabaseEngine) -> SaleResponse:
    with Session(engine) as session:
        sale = session.get(Sale, sale_id)
        if sale is None:
            raise AppError(ErrorCode.SALE_NOT_FOUND, "Venda não encontrada.")
        return SaleResponse.model_validate(sale)


def _lock_products(session: Session, items: list[SaleItemRequest]) -> dict[int, Product]:
    """Trava os produtos sempre na ordem do id.

    Sem ordem fixa, uma venda de A e B e outra de B e A poderiam esperar uma pela outra (deadlock).
    """
    ids = [item.product_id for item in items]
    products = {
        product.id: product
        for product in session.scalars(
            select(Product).where(Product.id.in_(ids)).order_by(Product.id).with_for_update()
        )
    }
    for product_id in ids:
        if product_id not in products:
            raise AppError(ErrorCode.PRODUCT_NOT_FOUND, f"Produto {product_id} não encontrado.")
        if not products[product_id].active:
            raise AppError(
                ErrorCode.PRODUCT_INACTIVE, f"{products[product_id].name} está fora de venda."
            )
    return products


def _build_item(product: Product, quantity: int) -> SaleItem:
    return SaleItem(
        product_id=product.id,
        product_name=product.name,
        unit_price_cents=product.price_cents,
        quantity=quantity,
        total_cents=product.price_cents * quantity,
    )


def _calculate_change(total_cents: int, payments: list[PaymentRequest]) -> int:
    """Troco da venda. Só o dinheiro pode passar do total."""
    paid_cents = sum(payment.amount_cents for payment in payments)
    cash_cents = sum(
        payment.amount_cents for payment in payments if payment.method == PaymentMethod.CASH
    )
    change_cents = paid_cents - total_cents
    if change_cents < 0:
        raise AppError(
            ErrorCode.PAYMENT_INSUFFICIENT, f"Faltam {-change_cents} centavos para pagar a venda."
        )
    if change_cents > cash_cents:
        raise AppError(
            ErrorCode.CHANGE_EXCEEDS_CASH, "Cartão e Pix não podem passar do total da venda."
        )
    return change_cents
