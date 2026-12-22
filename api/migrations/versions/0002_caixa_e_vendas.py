"""caixa e vendas"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "cash_sessions",
        sa.Column("id", sa.Integer(), sa.Identity(always=True), nullable=False),
        sa.Column("register_number", sa.Integer(), nullable=False),
        sa.Column("opening_cents", sa.BigInteger(), nullable=False),
        sa.Column("expected_cents", sa.BigInteger(), nullable=True),
        sa.Column("counted_cents", sa.BigInteger(), nullable=True),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "opened_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "counted_cents >= 0", name=op.f("ck_cash_sessions_counted_not_negative")
        ),
        sa.CheckConstraint(
            "num_nulls(closed_at, expected_cents, counted_cents) IN (0, 3)",
            name=op.f("ck_cash_sessions_closed_complete"),
        ),
        sa.CheckConstraint(
            "opening_cents >= 0", name=op.f("ck_cash_sessions_opening_not_negative")
        ),
        sa.CheckConstraint("register_number > 0", name=op.f("ck_cash_sessions_register_positive")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_cash_sessions")),
    )
    op.create_index(
        "uq_cash_sessions_open_register",
        "cash_sessions",
        ["register_number"],
        unique=True,
        postgresql_where=sa.text("closed_at IS NULL"),
    )
    op.create_table(
        "sales",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("cash_session_id", sa.Integer(), nullable=False),
        sa.Column("total_cents", sa.BigInteger(), nullable=False),
        sa.Column("change_cents", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.CheckConstraint("change_cents >= 0", name=op.f("ck_sales_change_not_negative")),
        sa.CheckConstraint("total_cents > 0", name=op.f("ck_sales_total_positive")),
        sa.ForeignKeyConstraint(
            ["cash_session_id"], ["cash_sessions.id"], name=op.f("fk_sales_cash_session_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sales")),
    )
    op.create_index("ix_sales_cash_session_id_id", "sales", ["cash_session_id", "id"], unique=False)
    op.create_table(
        "payments",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("sale_id", sa.BigInteger(), nullable=False),
        sa.Column("method", sa.String(length=20), nullable=False),
        sa.Column("amount_cents", sa.BigInteger(), nullable=False),
        sa.CheckConstraint(
            "method IN ('CASH', 'SIMULATED_CARD', 'SIMULATED_PIX')",
            name=op.f("ck_payments_method_known"),
        ),
        sa.CheckConstraint("amount_cents > 0", name=op.f("ck_payments_amount_positive")),
        sa.ForeignKeyConstraint(["sale_id"], ["sales.id"], name=op.f("fk_payments_sale_id")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_payments")),
    )
    op.create_index("ix_payments_sale_id", "payments", ["sale_id"], unique=False)
    op.create_table(
        "sale_items",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("sale_id", sa.BigInteger(), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("product_name", sa.String(length=120), nullable=False),
        sa.Column("unit_price_cents", sa.Integer(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("total_cents", sa.BigInteger(), nullable=False),
        sa.CheckConstraint("quantity > 0", name=op.f("ck_sale_items_quantity_positive")),
        sa.CheckConstraint(
            "total_cents = unit_price_cents::bigint * quantity",
            name=op.f("ck_sale_items_total_matches_quantity"),
        ),
        sa.CheckConstraint("unit_price_cents > 0", name=op.f("ck_sale_items_unit_price_positive")),
        sa.ForeignKeyConstraint(
            ["product_id"], ["products.id"], name=op.f("fk_sale_items_product_id")
        ),
        sa.ForeignKeyConstraint(["sale_id"], ["sales.id"], name=op.f("fk_sale_items_sale_id")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sale_items")),
        sa.UniqueConstraint("sale_id", "product_id", name="uq_sale_items_sale_id_product_id"),
    )
    op.add_column("stock_movements", sa.Column("sale_id", sa.BigInteger(), nullable=True))
    op.create_foreign_key(
        op.f("fk_stock_movements_sale_id"), "stock_movements", "sales", ["sale_id"], ["id"]
    )


def downgrade() -> None:
    op.drop_constraint(op.f("fk_stock_movements_sale_id"), "stock_movements", type_="foreignkey")
    op.drop_column("stock_movements", "sale_id")
    op.drop_table("sale_items")
    op.drop_index("ix_payments_sale_id", table_name="payments")
    op.drop_table("payments")
    op.drop_index("ix_sales_cash_session_id_id", table_name="sales")
    op.drop_table("sales")
    op.drop_index(
        "uq_cash_sessions_open_register",
        table_name="cash_sessions",
        postgresql_where=sa.text("closed_at IS NULL"),
    )
    op.drop_table("cash_sessions")
