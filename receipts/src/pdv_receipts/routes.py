import logging
import sqlite3
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Request
from pydantic import BaseModel, ConfigDict, Field

from pdv_receipts.errors import AppError, ErrorCode, error_responses
from pdv_receipts.store import ReceiptStore

logger = logging.getLogger(__name__)

router = APIRouter()


class HealthResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ok"] = "ok"


class ReceiptResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    sale_id: int
    text: str = Field(description="Recibo pronto, em colunas de largura fixa.")
    created_at: datetime


def get_store(request: Request) -> ReceiptStore:
    store: ReceiptStore = request.app.state.store
    return store


Store = Annotated[ReceiptStore, Depends(get_store)]


@router.get(
    "/receipts/{sale_id}",
    operation_id="getReceipt",
    tags=["receipts"],
    summary="Consultar o recibo de uma venda",
    description=(
        "O recibo é simulado, não é documento fiscal. Ele é gerado depois da venda, pela fila: "
        "logo depois de vender, RECEIPT_NOT_FOUND pode querer dizer que ainda não chegou."
    ),
    responses=error_responses(ErrorCode.RECEIPT_NOT_FOUND, ErrorCode.VALIDATION_ERROR),
)
def get_receipt(
    sale_id: Annotated[int, Path(ge=1, le=9_007_199_254_740_991)], store: Store
) -> ReceiptResponse:
    receipt = store.find(sale_id)
    if receipt is None:
        raise AppError(ErrorCode.RECEIPT_NOT_FOUND, "Ainda não há recibo desta venda.")
    return ReceiptResponse.model_validate(receipt)


@router.get(
    "/health/live",
    operation_id="getHealthLive",
    tags=["health"],
    summary="Processo de pé",
    description="Responde 200 se o processo está rodando.",
)
async def get_health_live() -> HealthResponse:
    return HealthResponse()


@router.get(
    "/health/ready",
    operation_id="getHealthReady",
    tags=["health"],
    summary="Pronto para receber requisições",
    description=(
        "Responde 200 se o SQLite responder. A fila não entra na conta: sem ela, os recibos já "
        "gravados continuam disponíveis."
    ),
    responses=error_responses(ErrorCode.DATABASE_UNAVAILABLE),
)
def get_health_ready(store: Store) -> HealthResponse:
    try:
        store.ping()
    except sqlite3.Error as error:
        logger.warning("banco indisponível: %s", type(error).__name__)
        raise AppError(ErrorCode.DATABASE_UNAVAILABLE, "Banco de dados indisponível.") from error
    return HealthResponse()
