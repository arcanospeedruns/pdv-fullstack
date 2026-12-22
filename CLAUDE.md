# PDV Full Stack

API em Python 3.13 (FastAPI, SQLAlchemy síncrono, psycopg) com PostgreSQL 18. O mapa do código e as decisões estão no `README.md`.

## Comandos

Rodar dentro de `api/`, com o Docker aberto:

- `uv run scripts/check.py`: todas as verificações. Tem que passar antes de cada commit.
- `uv run ruff format .`: corrige o formato.
- `uv run scripts/openapi.py`: regenera o `openapi.json`.
- `uv run pytest tests/test_health.py`: um arquivo de teste só.
- `uv run alembic revision --autogenerate --rev-id <próximo> -m "<o que mudou>"`: migração nova. Precisa da `DATABASE_URL` e do banco na última versão. Ler o arquivo antes de usar.

## Rota nova

1. Criar `routes/<recurso>/schemas.py` com modelos pydantic `extra="forbid"`, na entrada e na saída.
2. Criar `routes/<recurso>/router.py`. Toda rota tem `operation_id`, `tags`, `summary`, `description` e os erros em `responses`, com `error_responses(...)`.
3. Registrar o router em `app.py`.
4. Erro novo: código em `ErrorCode` e status em `ERROR_STATUS`, no `errors.py`.
5. Testar também os erros esperados, contra o Postgres dos testes.
6. Regenerar o `openapi.json`.

## Regras

- Escrita recebe `request_id` (corpo herda de `WriteRequest`) e passa por `run_once`.
- Quem altera um cadastro manda `expected_version`.
- Saldo de estoque só muda por `change_stock` (`stock.py`), com a linha do produto travada.
- Ordem das travas: primeiro o caixa, depois os produtos por id. Outra ordem pode dar deadlock.
- Toda venda sobe a `version` do caixa: o fechamento depende disso.
- Migração que já está na main não é editada: criar outra, só aditiva.
- Dinheiro em centavos, inteiro. Nunca float.
- Datas em UTC, ISO 8601.
- Rota que usa o banco é `def`, não `async def`: a consulta bloqueia.
- Log sem body, headers, query string ou dado sensível.
- Simulação de pagamento ou nota fiscal sempre marcada como simulação.
- Commits só no nome do autor, sem linha de coautoria.

## Armadilhas

- A versão do Postgres aparece em `compose.yaml` e em `api/tests/conftest.py`. Mudar nos dois.
- A imagem do Postgres 18 guarda os dados em `/var/lib/postgresql`, não em `/var/lib/postgresql/data`.
- O autogenerate do Alembic não vê `CheckConstraint` nova em tabela que já existe: escrever à mão. O `test_migrations.py` também não pega.
- Campo novo na resposta de uma escrita precisa de valor padrão: o `run_once` relê respostas gravadas antes de o campo existir.
- O commit da transação fica dentro da rota (`run_once`), não numa dependência com `yield`, que por padrão só termina depois de a resposta sair.
