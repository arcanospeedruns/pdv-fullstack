from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints

from pdv_api.idempotency import WriteRequest
from pdv_api.routes.users.schemas import NewPassword, UserFullName, Username


class LoginRequest(BaseModel):
    """Sem `request_id`: repetir um login só cria outra sessão, e o token não pode ser guardado."""

    model_config = ConfigDict(extra="forbid")

    # Aceita mais do que o cadastro: um usuário fora do formato é só um login errado.
    username: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            to_lower=True,
            min_length=1,
            max_length=32,
            pattern=r"^[^\x00-\x1f]*$",
        ),
    ]
    password: SecretStr = Field(min_length=1, max_length=128)


class SetupRequest(WriteRequest):
    model_config = ConfigDict(extra="forbid")

    username: Username
    name: UserFullName
    password: NewPassword


class SetupResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    needs_setup: bool = Field(description="Verdadeiro enquanto não há ninguém cadastrado.")


class LogoutResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ok"] = "ok"
