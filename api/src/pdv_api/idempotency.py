import hashlib
import json
from collections.abc import Callable
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import Engine
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from pdv_api.errors import AppError, ErrorCode
from pdv_api.models import ProcessedRequest


class WriteRequest(BaseModel):
    """Base de todo corpo de escrita."""

    request_id: UUID


def _fingerprint(operation: str, body: WriteRequest) -> str:
    content = json.dumps([operation, body.model_dump(mode="json")], sort_keys=True)
    return hashlib.sha256(content.encode()).hexdigest()


def run_once[ResponseT: BaseModel](
    engine: Engine,
    operation: str,
    body: WriteRequest,
    response_type: type[ResponseT],
    write: Callable[[Session], ResponseT],
) -> ResponseT:
    """Executa `write` uma vez por request_id. Na repetição, devolve a resposta guardada.

    O request_id e a escrita ficam na mesma transação: ou os dois são gravados, ou nenhum.
    Se `write` falhar, o request_id fica livre para uma nova tentativa.
    """
    fingerprint = _fingerprint(operation, body)

    with Session(engine) as session, session.begin():
        # Se outra transação está gravando o mesmo request_id, o Postgres espera ela terminar aqui.
        is_new = session.scalar(
            insert(ProcessedRequest)
            .values(request_id=body.request_id, fingerprint=fingerprint)
            .on_conflict_do_nothing()
            .returning(ProcessedRequest.request_id)
        )
        processed = session.get_one(ProcessedRequest, body.request_id)

        if is_new is None:
            if processed.fingerprint != fingerprint:
                raise AppError(
                    ErrorCode.REQUEST_ID_REUSED, "Este request_id já foi usado em outra operação."
                )
            return response_type.model_validate(processed.response)

        response = write(session)
        processed.response = response.model_dump(mode="json")
        return response
