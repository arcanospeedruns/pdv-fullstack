import logging
from enum import StrEnum
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError

logger = logging.getLogger(__name__)


class ErrorCode(StrEnum):
    """Códigos estáveis: o front decide o que fazer pelo código, nunca pelo texto."""

    CASH_SESSION_ALREADY_OPEN = "CASH_SESSION_ALREADY_OPEN"
    CASH_SESSION_CLOSED = "CASH_SESSION_CLOSED"
    CASH_SESSION_NOT_FOUND = "CASH_SESSION_NOT_FOUND"
    CHANGE_EXCEEDS_CASH = "CHANGE_EXCEEDS_CASH"
    CROSS_ORIGIN_REQUEST = "CROSS_ORIGIN_REQUEST"
    DATABASE_UNAVAILABLE = "DATABASE_UNAVAILABLE"
    INSUFFICIENT_STOCK = "INSUFFICIENT_STOCK"
    INTERNAL_ERROR = "INTERNAL_ERROR"
    INVALID_CREDENTIALS = "INVALID_CREDENTIALS"
    LAST_MANAGER = "LAST_MANAGER"
    NOT_AUTHENTICATED = "NOT_AUTHENTICATED"
    PAYMENT_INSUFFICIENT = "PAYMENT_INSUFFICIENT"
    PERMISSION_DENIED = "PERMISSION_DENIED"
    PRODUCT_CODE_TAKEN = "PRODUCT_CODE_TAKEN"
    PRODUCT_INACTIVE = "PRODUCT_INACTIVE"
    PRODUCT_NOT_FOUND = "PRODUCT_NOT_FOUND"
    REQUEST_ID_REUSED = "REQUEST_ID_REUSED"
    SALE_NOT_FOUND = "SALE_NOT_FOUND"
    SALE_TOTAL_CHANGED = "SALE_TOTAL_CHANGED"
    SETUP_ALREADY_DONE = "SETUP_ALREADY_DONE"
    TOO_MANY_ATTEMPTS = "TOO_MANY_ATTEMPTS"
    USERNAME_TAKEN = "USERNAME_TAKEN"
    USER_NOT_FOUND = "USER_NOT_FOUND"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    VERSION_CONFLICT = "VERSION_CONFLICT"


# Único lugar que liga código de erro a status HTTP.
ERROR_STATUS: dict[ErrorCode, HTTPStatus] = {
    ErrorCode.CASH_SESSION_ALREADY_OPEN: HTTPStatus.CONFLICT,
    ErrorCode.CASH_SESSION_CLOSED: HTTPStatus.CONFLICT,
    ErrorCode.CASH_SESSION_NOT_FOUND: HTTPStatus.NOT_FOUND,
    ErrorCode.CHANGE_EXCEEDS_CASH: HTTPStatus.UNPROCESSABLE_CONTENT,
    ErrorCode.CROSS_ORIGIN_REQUEST: HTTPStatus.FORBIDDEN,
    ErrorCode.DATABASE_UNAVAILABLE: HTTPStatus.SERVICE_UNAVAILABLE,
    ErrorCode.INSUFFICIENT_STOCK: HTTPStatus.CONFLICT,
    ErrorCode.INTERNAL_ERROR: HTTPStatus.INTERNAL_SERVER_ERROR,
    ErrorCode.INVALID_CREDENTIALS: HTTPStatus.UNAUTHORIZED,
    ErrorCode.LAST_MANAGER: HTTPStatus.CONFLICT,
    ErrorCode.NOT_AUTHENTICATED: HTTPStatus.UNAUTHORIZED,
    ErrorCode.PAYMENT_INSUFFICIENT: HTTPStatus.UNPROCESSABLE_CONTENT,
    ErrorCode.PERMISSION_DENIED: HTTPStatus.FORBIDDEN,
    ErrorCode.PRODUCT_CODE_TAKEN: HTTPStatus.CONFLICT,
    ErrorCode.PRODUCT_INACTIVE: HTTPStatus.CONFLICT,
    ErrorCode.PRODUCT_NOT_FOUND: HTTPStatus.NOT_FOUND,
    ErrorCode.REQUEST_ID_REUSED: HTTPStatus.CONFLICT,
    ErrorCode.SALE_NOT_FOUND: HTTPStatus.NOT_FOUND,
    ErrorCode.SALE_TOTAL_CHANGED: HTTPStatus.CONFLICT,
    ErrorCode.SETUP_ALREADY_DONE: HTTPStatus.CONFLICT,
    ErrorCode.TOO_MANY_ATTEMPTS: HTTPStatus.TOO_MANY_REQUESTS,
    ErrorCode.USERNAME_TAKEN: HTTPStatus.CONFLICT,
    ErrorCode.USER_NOT_FOUND: HTTPStatus.NOT_FOUND,
    ErrorCode.VALIDATION_ERROR: HTTPStatus.UNPROCESSABLE_CONTENT,
    ErrorCode.VERSION_CONFLICT: HTTPStatus.CONFLICT,
}


class ErrorResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: ErrorCode
    message: str


class AppError(Exception):
    """Erro esperado, que o cliente da API precisa saber tratar."""

    def __init__(self, code: ErrorCode, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def error_responses(*codes: ErrorCode) -> dict[int | str, dict[str, Any]]:
    """Monta o `responses` de uma rota: um item por status, com os códigos possíveis."""
    responses: dict[int | str, dict[str, Any]] = {}
    for status in sorted({ERROR_STATUS[code] for code in codes}):
        names = sorted(code.value for code in codes if ERROR_STATUS[code] == status)
        responses[status.value] = {"model": ErrorResponse, "description": ", ".join(names)}
    return responses


def error_response(request: Request, code: ErrorCode, message: str) -> JSONResponse:
    request.state.result_code = code.value  # vai para o log da requisição
    body = ErrorResponse(code=code, message=message)
    return JSONResponse(body.model_dump(mode="json"), status_code=ERROR_STATUS[code])


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, error: AppError) -> JSONResponse:
        return error_response(request, error.code, error.message)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, error: RequestValidationError
    ) -> JSONResponse:
        # Só o nome dos campos: o valor recusado não volta na resposta.
        fields = sorted({".".join(str(part) for part in item["loc"]) for item in error.errors()})
        return error_response(
            request, ErrorCode.VALIDATION_ERROR, f"Campos inválidos: {', '.join(fields)}."
        )

    @app.exception_handler(OperationalError)
    @app.exception_handler(PoolTimeoutError)
    async def handle_database_error(request: Request, error: SQLAlchemyError) -> JSONResponse:
        logger.warning("banco indisponível: %s", type(error).__name__)
        return error_response(
            request, ErrorCode.DATABASE_UNAVAILABLE, "Banco de dados indisponível."
        )
