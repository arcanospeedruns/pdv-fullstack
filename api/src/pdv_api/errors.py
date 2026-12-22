from enum import StrEnum
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict


class ErrorCode(StrEnum):
    """Códigos estáveis: o front decide o que fazer pelo código, nunca pelo texto."""

    DATABASE_UNAVAILABLE = "DATABASE_UNAVAILABLE"
    INTERNAL_ERROR = "INTERNAL_ERROR"


# Único lugar que liga código de erro a status HTTP.
ERROR_STATUS: dict[ErrorCode, HTTPStatus] = {
    ErrorCode.DATABASE_UNAVAILABLE: HTTPStatus.SERVICE_UNAVAILABLE,
    ErrorCode.INTERNAL_ERROR: HTTPStatus.INTERNAL_SERVER_ERROR,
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


def error_response(request: Request, code: ErrorCode, message: str) -> JSONResponse:
    request.state.result_code = code.value  # vai para o log da requisição
    body = ErrorResponse(code=code, message=message)
    return JSONResponse(body.model_dump(mode="json"), status_code=ERROR_STATUS[code])


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, error: AppError) -> JSONResponse:
        return error_response(request, error.code, error.message)
