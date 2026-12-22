# Desenvolvimento

## Verificar

Com o Docker aberto e o [uv](https://docs.astral.sh/uv/getting-started/installation/) instalado, que baixa o Python e as dependências:

```
cd api
uv run scripts/check.py
```

O serviço de recibos tem o mesmo comando, em `receipts/`. Para a tela, com o [Node.js](https://nodejs.org) 24:

```
cd web
npm ci
npm run check
```

Cada um confere formato, lint, tipos, contrato OpenAPI, testes e build. O CI roda os mesmos comandos a cada push e procura senhas commitadas.

## Mudar o código

| Para | Rode |
| --- | --- |
| Mexer na tela com atualização instantânea | `npm run dev` em `web/`, com o Docker Compose no ar |
| Atualizar os contêineres a cada mudança | `docker compose up --build --watch` |
| Corrigir o formato | `uv run ruff format .` em `api/` ou `receipts/`, `npm run format` em `web/` |
| Atualizar o contrato depois de mudar uma rota | `uv run scripts/openapi.py` em `api/` ou `receipts/`, e depois `npm run types` em `web/` |

Para mudar uma tabela, altere `models.py` e gere a migração em `api/`, com o banco no ar e a `DATABASE_URL` apontando para ele. O Docker Compose não abre a porta do banco para fora: use outro Postgres 18 ou abra a porta na sua máquina.

```
uv run alembic revision --autogenerate --rev-id 0006 -m "o que mudou"
```

Leia o arquivo gerado antes de usar. O Alembic não percebe tudo, como uma `CheckConstraint` nova em tabela que já existe.

## Mapa do código

```
api/
  src/pdv_api/
    main.py         lê o ambiente e sobe o servidor
    app.py          monta a aplicação: banco, erros, log e rotas
    config/env.py   variáveis de ambiente validadas
    database.py     pool de conexões
    models.py       tabelas e constraints
    events.py       eventos para a fila, gravados com a escrita (outbox)
    publisher.py    outro processo: lê a outbox e publica na fila
    auth.py         sessão, usuário logado e permissão de gerente
    cross_origin.py recusa escrita vinda de outro site (CSRF)
    passwords.py    hash e conferência de senha
    stock.py        muda o saldo e grava o movimento, para estoque e vendas
    idempotency.py  garante que uma escrita repetida só vale uma vez
    errors.py       códigos de erro e o status HTTP de cada um
    request_log.py  id e log de cada requisição
    routes/         uma pasta por recurso, com rotas e schemas
  migrations/       migrações do Alembic, em ordem
  tests/            pytest contra um Postgres de verdade
  scripts/          check e geração do openapi.json
  openapi.json      contrato da API, versionado
receipts/
  src/pdv_receipts/
    consumer.py     lê a fila, e declara a fila e a dead-letter
    receipt.py      monta o texto do recibo
    store.py        SQLite: tabela, gravação sem repetir e consulta
    routes.py       consulta de recibo e saúde
  tests/            pytest contra um RabbitMQ de verdade
contracts/          exemplo do evento, testado dos dois lados
docs/               decisões, desenvolvimento, imagens e runbooks
web/
  src/
    App.tsx         menu e rotas
    api/            cliente da API, com os tipos gerados do openapi.json
    auth/           login e criação do primeiro gerente
    team/           equipe: operadores e gerentes
    checkout/       caixa: abrir, buscar, carrinho, receber e fechar
    products/       cadastro e estoque
    report/         relatório do dia
    components/     janela, campo de dinheiro e mensagem de erro
  nginx.conf        serve a tela e repassa /api e /receipts-api
compose.yaml        banco, migrações, fila, API, publicador, recibos e tela
```
