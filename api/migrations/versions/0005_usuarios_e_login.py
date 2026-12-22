"""usuarios e login"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | Sequence[str] | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "login_attempts",
        sa.Column("username", sa.String(length=32), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column(
            "window_started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("username", name=op.f("pk_login_attempts")),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), sa.Identity(always=True), nullable=False),
        sa.Column("username", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.CheckConstraint("role IN ('CASHIER', 'MANAGER')", name=op.f("ck_users_role_known")),
        sa.CheckConstraint("username = lower(username)", name=op.f("ck_users_username_lowercase")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("username", name="uq_users_username"),
    )
    op.create_table(
        "user_sessions",
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_user_sessions_user_id")),
        sa.PrimaryKeyConstraint("token_hash", name=op.f("pk_user_sessions")),
    )
    op.create_index("ix_user_sessions_user_id", "user_sessions", ["user_id"], unique=False)
    op.add_column("cash_sessions", sa.Column("opened_by_id", sa.Integer(), nullable=True))
    op.add_column("cash_sessions", sa.Column("closed_by_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        op.f("fk_cash_sessions_opened_by_id"), "cash_sessions", "users", ["opened_by_id"], ["id"]
    )
    op.create_foreign_key(
        op.f("fk_cash_sessions_closed_by_id"), "cash_sessions", "users", ["closed_by_id"], ["id"]
    )
    op.add_column("sales", sa.Column("created_by_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        op.f("fk_sales_created_by_id"), "sales", "users", ["created_by_id"], ["id"]
    )
    op.add_column("stock_movements", sa.Column("created_by_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        op.f("fk_stock_movements_created_by_id"),
        "stock_movements",
        "users",
        ["created_by_id"],
        ["id"],
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("fk_stock_movements_created_by_id"), "stock_movements", type_="foreignkey"
    )
    op.drop_column("stock_movements", "created_by_id")
    op.drop_constraint(op.f("fk_sales_created_by_id"), "sales", type_="foreignkey")
    op.drop_column("sales", "created_by_id")
    op.drop_constraint(op.f("fk_cash_sessions_closed_by_id"), "cash_sessions", type_="foreignkey")
    op.drop_constraint(op.f("fk_cash_sessions_opened_by_id"), "cash_sessions", type_="foreignkey")
    op.drop_column("cash_sessions", "closed_by_id")
    op.drop_column("cash_sessions", "opened_by_id")
    op.drop_index("ix_user_sessions_user_id", table_name="user_sessions")
    op.drop_table("user_sessions")
    op.drop_table("users")
    op.drop_table("login_attempts")
