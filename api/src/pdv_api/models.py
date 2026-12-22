from datetime import datetime
from enum import StrEnum
from typing import Any, ClassVar
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

PRODUCT_CODE_CONSTRAINT = "uq_products_code"
OPEN_CASH_SESSION_INDEX = "uq_cash_sessions_open_register"
USERNAME_CONSTRAINT = "uq_users_username"


class UserRole(StrEnum):
    CASHIER = "CASHIER"
    MANAGER = "MANAGER"


class PaymentMethod(StrEnum):
    """O nome já diz o que é simulação: nenhum cartão ou Pix de verdade é cobrado."""

    CASH = "CASH"
    SIMULATED_CARD = "SIMULATED_CARD"
    SIMULATED_PIX = "SIMULATED_PIX"


class Base(DeclarativeBase):
    # Nome fixo para cada constraint: a migração e o código precisam citar pelo nome.
    metadata = MetaData(
        naming_convention={
            "pk": "pk_%(table_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
        }
    )
    type_annotation_map: ClassVar = {datetime: DateTime(timezone=True)}


class User(Base):
    """Quem usa o PDV. Não é apagado, é desativado: vendas e movimentos apontam para ele."""

    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("username", name=USERNAME_CONSTRAINT),
        CheckConstraint("username = lower(username)", name="username_lowercase"),
        CheckConstraint("role IN ('CASHIER', 'MANAGER')", name="role_known"),
    )

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    username: Mapped[str] = mapped_column(String(32))
    name: Mapped[str] = mapped_column(String(80))
    role: Mapped[str] = mapped_column(String(20))
    # Argon2id. A senha em si não fica guardada em lugar nenhum.
    password_hash: Mapped[str] = mapped_column(Text)
    active: Mapped[bool]
    version: Mapped[int] = mapped_column(server_default="1")
    created_at: Mapped[datetime] = mapped_column(server_default=func.clock_timestamp())


class UserSession(Base):
    """Um login aberto. Apagar a linha derruba o acesso na hora."""

    __tablename__ = "user_sessions"
    __table_args__ = (Index("ix_user_sessions_user_id", "user_id"),)

    # Só o hash do token: ler esta tabela não dá acesso a ninguém.
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.clock_timestamp())
    expires_at: Mapped[datetime]


class LoginAttempts(Base):
    """Tentativas de login por usuário, exista ele ou não. Some quando a pessoa consegue entrar."""

    __tablename__ = "login_attempts"

    username: Mapped[str] = mapped_column(String(32), primary_key=True)
    attempts: Mapped[int]
    window_started_at: Mapped[datetime] = mapped_column(server_default=func.clock_timestamp())


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        UniqueConstraint("code", name=PRODUCT_CODE_CONSTRAINT),
        CheckConstraint("price_cents > 0", name="price_positive"),
        CheckConstraint("stock_quantity >= 0", name="stock_not_negative"),
    )

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    code: Mapped[str] = mapped_column(String(32))
    name: Mapped[str] = mapped_column(String(120))
    price_cents: Mapped[int]
    active: Mapped[bool]
    # Saldo atual. Só muda junto com uma linha nova em stock_movements.
    stock_quantity: Mapped[int] = mapped_column(BigInteger, server_default="0")
    # Sobe quando o cadastro muda. Movimento de estoque não mexe nela.
    version: Mapped[int] = mapped_column(server_default="1")
    created_at: Mapped[datetime] = mapped_column(server_default=func.clock_timestamp())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.clock_timestamp())


class StockMovement(Base):
    """Histórico do estoque. A soma das linhas de um produto é o saldo dele."""

    __tablename__ = "stock_movements"
    __table_args__ = (
        CheckConstraint("quantity_change <> 0", name="change_not_zero"),
        CheckConstraint("stock_after >= 0", name="stock_after_not_negative"),
        Index("ix_stock_movements_product_id_id", "product_id", "id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    quantity_change: Mapped[int]
    stock_after: Mapped[int] = mapped_column(BigInteger)
    reason: Mapped[str] = mapped_column(String(200))
    # Preenchido quando a saída foi uma venda.
    sale_id: Mapped[int | None] = mapped_column(ForeignKey("sales.id"))
    # Quem fez. Nulo só no que é de antes do login existir, como nas outras tabelas.
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.clock_timestamp())

    created_by: Mapped[User | None] = relationship()

    @property
    def created_by_name(self) -> str | None:
        return None if self.created_by is None else self.created_by.name


class CashSession(Base):
    """O caixa entre a abertura e o fechamento, com o dinheiro da gaveta."""

    __tablename__ = "cash_sessions"
    __table_args__ = (
        CheckConstraint("register_number > 0", name="register_positive"),
        CheckConstraint("opening_cents >= 0", name="opening_not_negative"),
        CheckConstraint("counted_cents >= 0", name="counted_not_negative"),
        # Ou está aberto e sem nada do fechamento, ou fechado e com tudo.
        CheckConstraint(
            "num_nulls(closed_at, expected_cents, counted_cents) IN (0, 3)", name="closed_complete"
        ),
        # Único só entre os abertos: o mesmo caixa abre de novo depois de fechar.
        Index(
            OPEN_CASH_SESSION_INDEX,
            "register_number",
            unique=True,
            postgresql_where=text("closed_at IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    register_number: Mapped[int]
    opening_cents: Mapped[int] = mapped_column(BigInteger)
    # O que deveria haver na gaveta e o que foi contado. Só no fechamento.
    expected_cents: Mapped[int | None] = mapped_column(BigInteger)
    counted_cents: Mapped[int | None] = mapped_column(BigInteger)
    # Sobe também a cada venda: fechar com um resumo antigo dá conflito.
    version: Mapped[int] = mapped_column(server_default="1")
    opened_at: Mapped[datetime] = mapped_column(server_default=func.clock_timestamp())
    closed_at: Mapped[datetime | None]
    opened_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    closed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))

    opened_by: Mapped[User | None] = relationship(foreign_keys=opened_by_id)
    closed_by: Mapped[User | None] = relationship(foreign_keys=closed_by_id)


class Sale(Base):
    """Venda finalizada. Não é alterada depois de gravada."""

    __tablename__ = "sales"
    __table_args__ = (
        CheckConstraint("total_cents > 0", name="total_positive"),
        CheckConstraint("change_cents >= 0", name="change_not_negative"),
        Index("ix_sales_cash_session_id_id", "cash_session_id", "id"),
        Index("ix_sales_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    cash_session_id: Mapped[int] = mapped_column(ForeignKey("cash_sessions.id"))
    total_cents: Mapped[int] = mapped_column(BigInteger)
    # Troco. Soma dos pagamentos = total + troco.
    change_cents: Mapped[int] = mapped_column(BigInteger)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.clock_timestamp())

    created_by: Mapped[User | None] = relationship()

    items: Mapped[list["SaleItem"]] = relationship(order_by="SaleItem.id")
    payments: Mapped[list["Payment"]] = relationship(order_by="Payment.id")

    @property
    def created_by_name(self) -> str | None:
        return None if self.created_by is None else self.created_by.name


class SaleItem(Base):
    __tablename__ = "sale_items"
    __table_args__ = (
        UniqueConstraint("sale_id", "product_id", name="uq_sale_items_sale_id_product_id"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("unit_price_cents > 0", name="unit_price_positive"),
        CheckConstraint(
            "total_cents = unit_price_cents::bigint * quantity", name="total_matches_quantity"
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    sale_id: Mapped[int] = mapped_column(ForeignKey("sales.id"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    # Cópia do cadastro na hora da venda: mudar o produto depois não muda a venda.
    product_name: Mapped[str] = mapped_column(String(120))
    unit_price_cents: Mapped[int]
    quantity: Mapped[int]
    total_cents: Mapped[int] = mapped_column(BigInteger)


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint(
            "method IN ('CASH', 'SIMULATED_CARD', 'SIMULATED_PIX')", name="method_known"
        ),
        CheckConstraint("amount_cents > 0", name="amount_positive"),
        Index("ix_payments_sale_id", "sale_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    sale_id: Mapped[int] = mapped_column(ForeignKey("sales.id"))
    method: Mapped[str] = mapped_column(String(20))
    # O que o cliente entregou. No dinheiro, pode incluir o troco.
    amount_cents: Mapped[int] = mapped_column(BigInteger)


class OutboxEvent(Base):
    """Eventos para a fila, gravados junto com a escrita que os causou. O publicador os envia."""

    __tablename__ = "outbox_events"
    __table_args__ = (
        UniqueConstraint("event_id", name="uq_outbox_events_event_id"),
        # Só os pendentes entram no índice: ele fica pequeno mesmo com anos de vendas.
        Index("ix_outbox_events_pending", "id", postgresql_where=text("published_at IS NULL")),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    # Vai na mensagem: é por ele que se reconhece uma repetição.
    event_id: Mapped[UUID]
    type: Mapped[str] = mapped_column(String(100))
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(server_default=func.clock_timestamp())
    # Vazio enquanto a fila não confirmou que guardou a mensagem.
    published_at: Mapped[datetime | None]


class ProcessedRequest(Base):
    """Escritas já feitas, para repetir a resposta em vez de repetir a escrita."""

    __tablename__ = "processed_requests"

    request_id: Mapped[UUID] = mapped_column(primary_key=True)
    fingerprint: Mapped[str] = mapped_column(Text)
    response: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(server_default=func.clock_timestamp())
