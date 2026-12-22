from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Path, Query
from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session

from pdv_api.auth import CurrentUser
from pdv_api.database import DatabaseEngine, flush_unique
from pdv_api.errors import AppError, ErrorCode, error_responses
from pdv_api.idempotency import run_once
from pdv_api.models import (
    OPEN_CASH_SESSION_INDEX,
    CashSession,
    Payment,
    PaymentMethod,
    Sale,
    User,
)
from pdv_api.routes.cash_sessions.schemas import (
    CashSessionListResponse,
    CashSessionResponse,
    CloseCashSessionRequest,
    OpenCashSessionRequest,
)
from pdv_api.routes.common import MAX_INTEGER, Limit, Offset

router = APIRouter(prefix="/cash-sessions", tags=["cash-sessions"])

CashSessionId = Annotated[int, Path(ge=1, le=MAX_INTEGER)]


@router.post(
    "",
    status_code=201,
    operation_id="openCashSession",
    summary="Abrir caixa",
    description="Abre o caixa com o fundo de troco. Cada número de caixa só tem um aberto por vez.",
    responses=error_responses(
        ErrorCode.CASH_SESSION_ALREADY_OPEN,
        ErrorCode.CROSS_ORIGIN_REQUEST,
        ErrorCode.REQUEST_ID_REUSED,
        ErrorCode.VALIDATION_ERROR,
        ErrorCode.DATABASE_UNAVAILABLE,
    ),
)
def open_cash_session(
    body: OpenCashSessionRequest, engine: DatabaseEngine, user: CurrentUser
) -> CashSessionResponse:
    def write(session: Session) -> CashSessionResponse:
        cash_session = CashSession(
            register_number=body.register_number,
            opening_cents=body.opening_cents,
            opened_by_id=user.id,
        )
        session.add(cash_session)
        flush_unique(
            session,
            OPEN_CASH_SESSION_INDEX,
            AppError(
                ErrorCode.CASH_SESSION_ALREADY_OPEN,
                f"O caixa {body.register_number} já está aberto.",
            ),
        )
        return _to_responses(session, [cash_session])[0]

    return run_once(engine, "openCashSession", body, CashSessionResponse, write)


@router.get(
    "",
    operation_id="listCashSessions",
    summary="Listar caixas",
    description="Do mais novo para o mais antigo. Use `open_only` para achar o caixa aberto.",
    responses=error_responses(ErrorCode.VALIDATION_ERROR, ErrorCode.DATABASE_UNAVAILABLE),
)
def list_cash_sessions(
    engine: DatabaseEngine,
    register_number: Annotated[int | None, Query(ge=1, le=999)] = None,
    open_only: bool = False,
    limit: Limit = 50,
    offset: Offset = 0,
) -> CashSessionListResponse:
    filters: list[ColumnElement[bool]] = []
    if register_number is not None:
        filters.append(CashSession.register_number == register_number)
    if open_only:
        filters.append(CashSession.closed_at.is_(None))

    with Session(engine) as session:
        total = session.scalar(select(func.count()).select_from(CashSession).where(*filters)) or 0
        cash_sessions = session.scalars(
            select(CashSession)
            .where(*filters)
            .order_by(CashSession.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()
        items = _to_responses(session, cash_sessions)
    return CashSessionListResponse(items=items, total=total)


@router.get(
    "/{cash_session_id}",
    operation_id="getCashSession",
    summary="Consultar caixa",
    description="Devolve o caixa com o resumo das vendas por forma de pagamento.",
    responses=error_responses(
        ErrorCode.CASH_SESSION_NOT_FOUND,
        ErrorCode.VALIDATION_ERROR,
        ErrorCode.DATABASE_UNAVAILABLE,
    ),
)
def get_cash_session(cash_session_id: CashSessionId, engine: DatabaseEngine) -> CashSessionResponse:
    with Session(engine) as session:
        cash_session = session.get(CashSession, cash_session_id)
        if cash_session is None:
            raise AppError(ErrorCode.CASH_SESSION_NOT_FOUND, "Caixa não encontrado.")
        return _to_responses(session, [cash_session])[0]


@router.post(
    "/{cash_session_id}/close",
    operation_id="closeCashSession",
    summary="Fechar caixa",
    description=(
        "Grava o dinheiro contado e a diferença para o esperado. Uma diferença não impede o "
        "fechamento. Se entrou uma venda depois da `expected_version`, responde conflito."
    ),
    responses=error_responses(
        ErrorCode.CASH_SESSION_NOT_FOUND,
        ErrorCode.CASH_SESSION_CLOSED,
        ErrorCode.VERSION_CONFLICT,
        ErrorCode.CROSS_ORIGIN_REQUEST,
        ErrorCode.REQUEST_ID_REUSED,
        ErrorCode.VALIDATION_ERROR,
        ErrorCode.DATABASE_UNAVAILABLE,
    ),
)
def close_cash_session(
    cash_session_id: CashSessionId,
    body: CloseCashSessionRequest,
    engine: DatabaseEngine,
    user: CurrentUser,
) -> CashSessionResponse:
    def write(session: Session) -> CashSessionResponse:
        cash_session = lock_open_cash_session(session, cash_session_id)
        if cash_session.version != body.expected_version:
            raise AppError(
                ErrorCode.VERSION_CONFLICT,
                "O caixa mudou depois da consulta. Confira o resumo e tente de novo.",
            )
        cash_session.expected_cents = _to_responses(session, [cash_session])[0].expected_cents
        cash_session.counted_cents = body.counted_cents
        cash_session.closed_at = func.clock_timestamp()
        cash_session.closed_by = session.get_one(User, user.id)
        cash_session.version += 1
        session.flush()
        return _to_responses(session, [cash_session])[0]

    return run_once(engine, f"closeCashSession:{cash_session_id}", body, CashSessionResponse, write)


def lock_open_cash_session(session: Session, cash_session_id: int) -> CashSession:
    """Trava o caixa até o fim da transação: venda e fechamento do mesmo caixa entram em fila."""
    cash_session = session.get(CashSession, cash_session_id, with_for_update=True)
    if cash_session is None:
        raise AppError(ErrorCode.CASH_SESSION_NOT_FOUND, "Caixa não encontrado.")
    if cash_session.closed_at is not None:
        raise AppError(ErrorCode.CASH_SESSION_CLOSED, "Este caixa já foi fechado.")
    return cash_session


def _to_responses(
    session: Session, cash_sessions: Sequence[CashSession]
) -> list[CashSessionResponse]:
    """Monta os resumos com duas consultas, seja qual for a quantidade de caixas."""
    ids = [cash_session.id for cash_session in cash_sessions]
    # Separadas de propósito: num JOIN só, o troco contaria uma vez por pagamento da venda.
    sales = {
        cash_session_id: (count, int(change))
        for cash_session_id, count, change in session.execute(
            select(Sale.cash_session_id, func.count(), func.sum(Sale.change_cents))
            .where(Sale.cash_session_id.in_(ids))
            .group_by(Sale.cash_session_id)
        )
    }
    paid = {
        (cash_session_id, method): int(amount)
        for cash_session_id, method, amount in session.execute(
            select(Sale.cash_session_id, Payment.method, func.sum(Payment.amount_cents))
            .join(Payment, Payment.sale_id == Sale.id)
            .where(Sale.cash_session_id.in_(ids))
            .group_by(Sale.cash_session_id, Payment.method)
        )
    }

    responses = []
    for cash_session in cash_sessions:
        sales_count, change_cents = sales.get(cash_session.id, (0, 0))
        # O troco sai sempre da gaveta.
        cash_sales_cents = paid.get((cash_session.id, PaymentMethod.CASH), 0) - change_cents
        expected_cents = cash_session.expected_cents
        if expected_cents is None:
            expected_cents = cash_session.opening_cents + cash_sales_cents
        counted_cents = cash_session.counted_cents
        responses.append(
            CashSessionResponse(
                id=cash_session.id,
                register_number=cash_session.register_number,
                opening_cents=cash_session.opening_cents,
                sales_count=sales_count,
                cash_sales_cents=cash_sales_cents,
                simulated_card_sales_cents=paid.get(
                    (cash_session.id, PaymentMethod.SIMULATED_CARD), 0
                ),
                simulated_pix_sales_cents=paid.get(
                    (cash_session.id, PaymentMethod.SIMULATED_PIX), 0
                ),
                expected_cents=expected_cents,
                counted_cents=counted_cents,
                difference_cents=None if counted_cents is None else counted_cents - expected_cents,
                version=cash_session.version,
                opened_by_name=_name_of(cash_session.opened_by),
                closed_by_name=_name_of(cash_session.closed_by),
                opened_at=cash_session.opened_at,
                closed_at=cash_session.closed_at,
            )
        )
    return responses


def _name_of(user: User | None) -> str | None:
    return None if user is None else user.name
