from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints

from pdv_api.idempotency import WriteRequest
from pdv_api.models import UserRole
from pdv_api.routes.common import MAX_INTEGER

Username = Annotated[
    str,
    StringConstraints(pattern=r"^[a-z0-9._-]{3,32}$"),
    Field(description="Usado para entrar. Não muda depois.", examples=["ana"]),
]
UserFullName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=80, pattern=r"^[^\x00-\x1f]*$"
    ),
    Field(examples=["Ana Souza"]),
]
# SecretStr: a senha não aparece em log nem na impressão digital que o run_once grava.
NewPassword = Annotated[SecretStr, Field(min_length=8, max_length=128)]


class CreateUserRequest(WriteRequest):
    model_config = ConfigDict(extra="forbid")

    username: Username
    name: UserFullName
    role: UserRole
    password: NewPassword


class UpdateUserRequest(WriteRequest):
    model_config = ConfigDict(extra="forbid")

    expected_version: int = Field(
        strict=True, ge=1, le=MAX_INTEGER, description="A `version` que o cliente leu."
    )
    name: UserFullName
    role: UserRole
    active: bool = Field(strict=True)
    new_password: NewPassword | None = Field(
        default=None, description="Só para trocar a senha. Sem ela, a atual continua."
    )


class UserResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: int
    username: str
    name: str
    role: UserRole
    active: bool
    version: int
    created_at: datetime


class UserListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[UserResponse]
    total: int
