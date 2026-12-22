from enum import StrEnum
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict


class ErrorCode(StrEnum):
    """Códigos estáveis, no mesmo formato da API principal."""

    DATABASE_UNAVAILABLE = "DATABASE_UNAVAILABLE"
    INTERNAL_ERROR = "INTERNAL_ERROR"
    RECEIPT_NOT_FOUND = "RECEIPT_NOT_FOUND"
    VALIDATION_ERROR = "VALIDATION_ERROR"


# Único lugar que liga código de erro a status HTTP.
ERROR_STATUS: dict[ErrorCode, HTTPStatus] = {
    ErrorCode.DATABASE_UNAVAILABLE: HTTPStatus.SERVICE_UNAVAILABLE,
    ErrorCode.INTERNAL_ERROR: HTTPStatus.INTERNAL_SERVER_ERROR,
    ErrorCode.RECEIPT_NOT_FOUND: HTTPStatus.NOT_FOUND,
    ErrorCode.VALIDATION_ERROR: HTTPStatus.UNPROCESSABLE_CONTENT,
}


class ErrorResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: ErrorCode
    message: str


class AppError(Exception):
    def __init__(self, code: ErrorCode, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def error_responses(*codes: ErrorCode) -> dict[int | str, dict[str, Any]]:
    """Monta o `responses` de uma rota. Aqui cada código tem um status só dele."""
    return {
        ERROR_STATUS[code].value: {"model": ErrorResponse, "description": code.value}
        for code in codes
    }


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
        fields = sorted({".".join(str(part) for part in item["loc"]) for item in error.errors()})
        return error_response(
            request, ErrorCode.VALIDATION_ERROR, f"Campos inválidos: {', '.join(fields)}."
        )
