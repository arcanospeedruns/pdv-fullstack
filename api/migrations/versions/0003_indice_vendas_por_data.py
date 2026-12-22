"""índice de vendas por data"""

from collections.abc import Sequence

from alembic import op

revision: str = "0003"
down_revision: str | Sequence[str] | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index("ix_sales_created_at", "sales", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_sales_created_at", table_name="sales")
