from sqlalchemy.orm import Session

from pdv_api.errors import AppError, ErrorCode
from pdv_api.models import Product, StockMovement


def change_stock(
    session: Session,
    product: Product,
    quantity_change: int,
    reason: str,
    *,
    user_id: int,
    sale_id: int | None = None,
) -> StockMovement:
    """Único lugar que muda o saldo. Quem chama já travou a linha do produto (FOR UPDATE)."""
    stock_after = product.stock_quantity + quantity_change
    if stock_after < 0:
        raise AppError(
            ErrorCode.INSUFFICIENT_STOCK,
            f"Estoque insuficiente de {product.name}: há {product.stock_quantity} em estoque.",
        )
    product.stock_quantity = stock_after
    movement = StockMovement(
        product_id=product.id,
        quantity_change=quantity_change,
        stock_after=stock_after,
        reason=reason,
        sale_id=sale_id,
        created_by_id=user_id,
    )
    session.add(movement)
    return movement
