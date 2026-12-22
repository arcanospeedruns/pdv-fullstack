from typing import Annotated

from fastapi import APIRouter, Path, Query
from psycopg.errors import UniqueViolation
from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from pdv_api.database import DatabaseEngine
from pdv_api.errors import AppError, ErrorCode, error_responses
from pdv_api.idempotency import run_once
from pdv_api.models import PRODUCT_CODE_CONSTRAINT, Product, StockMovement
from pdv_api.routes.products.schemas import (
    MAX_INTEGER,
    CreateProductRequest,
    CreateStockMovementRequest,
    ProductListResponse,
    ProductResponse,
    StockMovementListResponse,
    StockMovementResponse,
    UpdateProductRequest,
)

router = APIRouter(prefix="/products", tags=["products"])

ProductId = Annotated[int, Path(ge=1, le=MAX_INTEGER)]
Limit = Annotated[int, Query(ge=1, le=100, description="Itens por página.")]
Offset = Annotated[int, Query(ge=0, le=MAX_INTEGER, description="Quantos itens pular.")]


@router.post(
    "",
    status_code=201,
    operation_id="createProduct",
    summary="Cadastrar produto",
    description="Cria o produto ativo e com estoque zero. O estoque entra por um movimento.",
    responses=error_responses(
        ErrorCode.PRODUCT_CODE_TAKEN,
        ErrorCode.REQUEST_ID_REUSED,
        ErrorCode.VALIDATION_ERROR,
        ErrorCode.DATABASE_UNAVAILABLE,
    ),
)
def create_product(body: CreateProductRequest, engine: DatabaseEngine) -> ProductResponse:
    def write(session: Session) -> ProductResponse:
        product = Product(code=body.code, name=body.name, price_cents=body.price_cents, active=True)
        session.add(product)
        _flush_product(session)
        return ProductResponse.model_validate(product)

    return run_once(engine, "createProduct", body, ProductResponse, write)


@router.get(
    "",
    operation_id="listProducts",
    summary="Listar e buscar produtos",
    description="Em ordem alfabética. A busca acha parte do nome ou o código exato.",
    responses=error_responses(ErrorCode.VALIDATION_ERROR, ErrorCode.DATABASE_UNAVAILABLE),
)
def list_products(
    engine: DatabaseEngine,
    search: Annotated[str, Query(max_length=120, pattern=r"^[^\x00-\x1f]*$")] = "",
    include_inactive: bool = False,
    limit: Limit = 50,
    offset: Offset = 0,
) -> ProductListResponse:
    filters: list[ColumnElement[bool]] = []
    term = search.strip()
    if term:
        # autoescape: um % ou _ digitado na busca vale como texto, não como curinga.
        filters.append(
            or_(Product.name.icontains(term, autoescape=True), Product.code == term.upper())
        )
    if not include_inactive:
        filters.append(Product.active.is_(True))

    with Session(engine) as session:
        total = session.scalar(select(func.count()).select_from(Product).where(*filters)) or 0
        products = session.scalars(
            select(Product)
            .where(*filters)
            # O id desempata nomes iguais, para um item não repetir nem sumir entre páginas.
            .order_by(func.lower(Product.name), Product.id)
            .limit(limit)
            .offset(offset)
        )
        items = [ProductResponse.model_validate(product) for product in products]
    return ProductListResponse(items=items, total=total)


@router.get(
    "/{product_id}",
    operation_id="getProduct",
    summary="Consultar produto",
    description="Devolve o produto, ativo ou não, com o saldo de estoque.",
    responses=error_responses(
        ErrorCode.PRODUCT_NOT_FOUND, ErrorCode.VALIDATION_ERROR, ErrorCode.DATABASE_UNAVAILABLE
    ),
)
def get_product(product_id: ProductId, engine: DatabaseEngine) -> ProductResponse:
    with Session(engine) as session:
        return ProductResponse.model_validate(_find_product(session, product_id))


@router.put(
    "/{product_id}",
    operation_id="updateProduct",
    summary="Alterar produto",
    description=(
        "Substitui os dados do cadastro. Só grava se `expected_version` for a versão atual. "
        "Para tirar um produto de venda, mande `active: false`."
    ),
    responses=error_responses(
        ErrorCode.PRODUCT_NOT_FOUND,
        ErrorCode.VERSION_CONFLICT,
        ErrorCode.PRODUCT_CODE_TAKEN,
        ErrorCode.REQUEST_ID_REUSED,
        ErrorCode.VALIDATION_ERROR,
        ErrorCode.DATABASE_UNAVAILABLE,
    ),
)
def update_product(
    product_id: ProductId, body: UpdateProductRequest, engine: DatabaseEngine
) -> ProductResponse:
    def write(session: Session) -> ProductResponse:
        product = _find_product(session, product_id, lock=True)
        if product.version != body.expected_version:
            raise AppError(
                ErrorCode.VERSION_CONFLICT,
                "O produto foi alterado por outra pessoa. Recarregue e tente de novo.",
            )
        product.code = body.code
        product.name = body.name
        product.price_cents = body.price_cents
        product.active = body.active
        product.version += 1
        product.updated_at = func.clock_timestamp()
        _flush_product(session)
        return ProductResponse.model_validate(product)

    return run_once(engine, f"updateProduct:{product_id}", body, ProductResponse, write)


@router.post(
    "/{product_id}/stock-movements",
    status_code=201,
    operation_id="createStockMovement",
    summary="Movimentar estoque",
    description="Registra uma entrada ou saída, com motivo, e atualiza o saldo do produto.",
    responses=error_responses(
        ErrorCode.PRODUCT_NOT_FOUND,
        ErrorCode.INSUFFICIENT_STOCK,
        ErrorCode.REQUEST_ID_REUSED,
        ErrorCode.VALIDATION_ERROR,
        ErrorCode.DATABASE_UNAVAILABLE,
    ),
)
def create_stock_movement(
    product_id: ProductId, body: CreateStockMovementRequest, engine: DatabaseEngine
) -> StockMovementResponse:
    def write(session: Session) -> StockMovementResponse:
        # Com a linha travada, ninguém muda o saldo entre a conferência e a gravação.
        product = _find_product(session, product_id, lock=True)
        stock_after = product.stock_quantity + body.quantity_change
        if stock_after < 0:
            raise AppError(
                ErrorCode.INSUFFICIENT_STOCK,
                f"Estoque insuficiente: há {product.stock_quantity} em estoque.",
            )
        product.stock_quantity = stock_after
        movement = StockMovement(
            product_id=product.id,
            quantity_change=body.quantity_change,
            stock_after=stock_after,
            reason=body.reason,
        )
        session.add(movement)
        session.flush()
        return StockMovementResponse.model_validate(movement)

    return run_once(engine, f"createStockMovement:{product_id}", body, StockMovementResponse, write)


@router.get(
    "/{product_id}/stock-movements",
    operation_id="listStockMovements",
    summary="Histórico de estoque",
    description="Movimentos do produto, do mais novo para o mais antigo.",
    responses=error_responses(
        ErrorCode.PRODUCT_NOT_FOUND, ErrorCode.VALIDATION_ERROR, ErrorCode.DATABASE_UNAVAILABLE
    ),
)
def list_stock_movements(
    product_id: ProductId, engine: DatabaseEngine, limit: Limit = 50, offset: Offset = 0
) -> StockMovementListResponse:
    of_product = StockMovement.product_id == product_id
    with Session(engine) as session:
        _find_product(session, product_id)
        total = session.scalar(select(func.count()).select_from(StockMovement).where(of_product))
        movements = session.scalars(
            select(StockMovement)
            .where(of_product)
            .order_by(StockMovement.id.desc())
            .limit(limit)
            .offset(offset)
        )
        items = [StockMovementResponse.model_validate(movement) for movement in movements]
    return StockMovementListResponse(items=items, total=total or 0)


def _find_product(session: Session, product_id: int, *, lock: bool = False) -> Product:
    """Com lock=True, trava a linha até o fim da transação (SELECT ... FOR UPDATE)."""
    product = session.get(Product, product_id, with_for_update=lock)
    if product is None:
        raise AppError(ErrorCode.PRODUCT_NOT_FOUND, "Produto não encontrado.")
    return product


def _flush_product(session: Session) -> None:
    """Grava e traduz código repetido. Consultar antes não basta: outro cadastro pode entrar."""
    try:
        session.flush()
    except IntegrityError as error:
        cause = error.orig
        if (
            isinstance(cause, UniqueViolation)
            and cause.diag.constraint_name == PRODUCT_CODE_CONSTRAINT
        ):
            raise AppError(
                ErrorCode.PRODUCT_CODE_TAKEN, "Já existe um produto com este código."
            ) from error
        raise
