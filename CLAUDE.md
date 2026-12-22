# PDV Full Stack

API em Python 3.13 (FastAPI, SQLAlchemy síncrono, psycopg) com PostgreSQL 18. O mapa do código e as decisões estão no `README.md`.

## Comandos

Rodar dentro de `api/`, com o Docker aberto:

- `uv run scripts/check.py`: todas as verificações. Tem que passar antes de cada commit.
- `uv run ruff format .`: corrige o formato.
- `uv run scripts/openapi.py`: regenera o `openapi.json`.
- `uv run pytest tests/test_health.py`: um arquivo de teste só.

## Rota nova

1. Criar `routes/<recurso>/schemas.py` com modelos pydantic `extra="forbid"`, na entrada e na saída.
2. Criar `routes/<recurso>/router.py`. Toda rota tem `operation_id`, `tags`, `summary`, `description` e os erros em `responses`.
3. Registrar o router em `app.py`.
4. Erro novo: código em `ErrorCode` e status em `ERROR_STATUS`, no `errors.py`.
5. Testar também os erros esperados, contra o Postgres dos testes.
6. Regenerar o `openapi.json`.

## Regras

- Dinheiro em centavos, inteiro. Nunca float.
- Datas em UTC, ISO 8601.
- Rota que usa o banco é `def`, não `async def`: a consulta bloqueia.
- Log sem body, headers, query string ou dado sensível.
- Simulação de pagamento ou nota fiscal sempre marcada como simulação.
- Commits só no nome do autor, sem linha de coautoria.

## Armadilhas

- A versão do Postgres aparece em `compose.yaml` e em `api/tests/conftest.py`. Mudar nos dois.
- A imagem do Postgres 18 guarda os dados em `/var/lib/postgresql`, não em `/var/lib/postgresql/data`.
