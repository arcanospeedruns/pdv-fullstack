# PDV Full Stack

API em Python 3.13 (FastAPI, SQLAlchemy síncrono, psycopg) com PostgreSQL 18, em `api/`. Serviço de recibos em Python, com SQLite, em `receipts/`, ligado à API por RabbitMQ. Tela em React + TypeScript (Vite, TanStack Query, openapi-fetch), em `web/`. O mapa do código está em `docs/desenvolvimento.md`, as decisões em `docs/decisoes.md` e o que fazer quando algo falha em `docs/runbooks/`.

## Comandos

Rodar dentro de `api/`, com o Docker aberto:

- `uv run scripts/check.py`: todas as verificações. Tem que passar antes de cada commit.
- `uv run ruff format .`: corrige o formato.
- `uv run scripts/openapi.py`: regenera o `openapi.json`.
- `uv run pytest tests/test_health.py`: um arquivo de teste só.
- `uv run alembic revision --autogenerate --rev-id <próximo> -m "<o que mudou>"`: migração nova. Precisa da `DATABASE_URL` e do banco na última versão. Ler o arquivo antes de usar.

Rodar dentro de `receipts/`: os mesmos `scripts/check.py`, `ruff format`, `scripts/openapi.py` e `pytest`.

Rodar dentro de `web/`:

- `npm run check`: todas as verificações da tela. Também tem que passar antes de cada commit.
- `npm run format`: corrige formato e lint.
- `npm run types`: regenera `src/api/schema.d.ts` e `src/api/receipts-schema.d.ts` a partir dos `openapi.json`. Não editar esses arquivos à mão.
- `npm run dev`: tela com atualização instantânea, usando a API do Docker Compose na porta 8000.

## Rota nova

1. Criar `routes/<recurso>/schemas.py` com modelos pydantic `extra="forbid"`, na entrada e na saída.
2. Criar `routes/<recurso>/router.py`. Toda rota tem `operation_id`, `tags`, `summary`, `description` e os erros em `responses`, com `error_responses(...)`.
3. Registrar o router em `app.py`.
4. Erro novo: código em `ErrorCode` e status em `ERROR_STATUS`, no `errors.py`.
5. Definir quem usa: `logged_in` ou `manager` no `app.py`, ou `Depends(require_manager)` na rota. Pôr o `operation_id` na lista certa do `test_auth.py`.
6. Testar também os erros esperados, contra o Postgres dos testes.
7. Regenerar o `openapi.json` e, em `web/`, os tipos.

## Regras

- Rota nova exige login. As exceções são saúde e `/auth`.
- Escrita que mexe em caixa, venda ou estoque grava quem fez (`user.id`).
- Senha entra como `SecretStr`: sem isso, o `run_once` gravaria um hash fraco dela.
- Rota que não é GET nunca aceita outra origem (`cross_origin.py`), e GET nunca grava.
- Escrita recebe `request_id` (corpo herda de `WriteRequest`) e passa por `run_once`. O login e o logout são a exceção.
- Quem altera um cadastro manda `expected_version`.
- Saldo de estoque só muda por `change_stock` (`stock.py`), com a linha do produto travada.
- Ordem das travas: primeiro o caixa, depois os produtos por id. Outra ordem pode dar deadlock.
- Toda venda sobe a `version` do caixa: o fechamento depende disso.
- A API nunca publica na fila: grava o evento na outbox, na transação da escrita (`events.py`). Quem publica é o `publisher.py`.
- Quem consome a fila aceita mensagem repetida e termina toda mensagem em ack ou reject.
- Evento: campo novo pode entrar, tirar ou renomear não. Mudou, atualizar `contracts/`, que os testes dos dois lados usam.
- Migração que já está na main não é editada: criar outra, só aditiva.
- Dinheiro em centavos, inteiro. Nunca float.
- Datas em UTC, ISO 8601.
- Rota que usa o banco é `def`, não `async def`: a consulta bloqueia.
- Log sem body, headers, query string ou dado sensível.
- Na tela, toda chamada à API passa por `unwrap` e todo erro é decidido pelo `code`, nunca pelo texto.
- O `request_id` nasce com o carrinho ou o formulário, não no envio: a repetição automática depende disso.
- Simulação de pagamento ou nota fiscal sempre marcada como simulação.
- Decisão nova vai em `docs/decisoes.md`. O `README.md` fica curto, só com o que já funciona.
- Commits só no nome do autor, sem linha de coautoria.

## Armadilhas

- A versão do Postgres aparece em `compose.yaml` e em `api/tests/conftest.py`. Mudar nos dois.
- A versão do RabbitMQ aparece em `compose.yaml`, `api/tests/test_outbox.py` e `receipts/tests/conftest.py`. O retry com espera exige 4.3 ou mais nova.
- No RabbitMQ 4.3+, `nack` com requeue não conta para o limite de entregas: usar `basic_reject`.
- Argumento de fila que já existe não muda: apagar a fila antes (`docs/runbooks/mensageria.md`).
- No pika, usar `pika.Connection`: a `BlockingConnection` está obsoleta. Os callbacks rodam em outra thread, e uma exceção neles só vai para o log.
- A imagem do Postgres 18 guarda os dados em `/var/lib/postgresql`, não em `/var/lib/postgresql/data`.
- O autogenerate do Alembic não vê `CheckConstraint` nova em tabela que já existe: escrever à mão. O `test_migrations.py` também não pega.
- Campo novo na resposta de uma escrita precisa de valor padrão: o `run_once` relê respostas gravadas antes de o campo existir.
- O commit da transação fica dentro da rota (`run_once`), não numa dependência com `yield`, que por padrão só termina depois de a resposta sair.
- O `showModal` põe o foco no primeiro botão da janela. Para focar outro elemento, usar `data-autofocus`: o `autoFocus` do React roda com o `<dialog>` ainda escondido.
- O nginx tem que repassar o `Host` original (`$http_host`): a API o compara com o `Origin`.
- Um `proxy_set_header` dentro de um `location` apaga os herdados do `server`. O `add_header` também.
- O cookie é `Secure`: nos testes, o `TestClient` precisa de `base_url` em https.
- Trava em `users` usa `key_share=True`: sem isso, seguraria as vendas, que apontam para o usuário.
- O nginx só aceita recursos do próprio endereço (Content-Security-Policy). Fonte ou script de fora não carrega.
- O TypeScript fica na 5.9: o `openapi-typescript` ainda não aceita versões mais novas.
