from typing import Annotated

from fastapi import Query

# Maior valor de uma coluna integer do Postgres.
MAX_INTEGER = 2_147_483_647

Limit = Annotated[int, Query(ge=1, le=100, description="Itens por página.")]
Offset = Annotated[int, Query(ge=0, le=MAX_INTEGER, description="Quantos itens pular.")]
