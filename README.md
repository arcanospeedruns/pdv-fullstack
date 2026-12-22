# PDV Full Stack

Ponto de venda (PDV) em construção, como projeto pessoal de portfólio. A ideia é cobrir o fluxo de um caixa: produtos, estoque, abertura e fechamento de caixa, vendas e um serviço assíncrono ligado por fila.

## O que já existe

- API em FastAPI ligada a um PostgreSQL, com verificação de saúde e log por requisição
- Tudo sobe com Docker Compose
- Formato, lint, tipos, testes, contrato OpenAPI e build da imagem verificados por um comando só, o mesmo que roda no CI

Próximas etapas: produtos e estoque, caixa e vendas, front em React + TypeScript, fila com serviço consumidor.

## Como rodar

Você precisa do [Docker Desktop](https://docs.docker.com/get-started/get-docker/).

1. Copie `.env.example` para `.env` e troque a senha:

   ```powershell
   Copy-Item .env.example .env
   ```

   No Linux ou macOS: `cp .env.example .env`

2. Suba tudo:

   ```
   docker compose up --build
   ```

3. Abra <http://localhost:8000/docs> para ver a documentação da API, ou <http://localhost:8000/health/ready> para confirmar que ela fala com o banco.

Para reiniciar a API sozinha a cada mudança no código, use `docker compose up --build --watch`. Para parar, `docker compose down`. Os dados do banco continuam no volume `db-data`.

A senha do banco é gravada na primeira vez que ele sobe. Trocar o `.env` depois não muda a senha do volume que já existe.

## Como verificar

Você precisa também do [uv](https://docs.astral.sh/uv/getting-started/installation/), que instala o Python e as dependências. Com o Docker aberto:

```
cd api
uv run scripts/check.py
```

Para corrigir o formato: `uv run ruff format .`

Para atualizar o contrato depois de mudar uma rota: `uv run scripts/openapi.py`

## Arquitetura

```
api/
  src/pdv_api/
    main.py         lê o ambiente e sobe o servidor
    app.py          monta a aplicação: banco, erros, log e rotas
    config/env.py   variáveis de ambiente validadas
    database.py     pool de conexões
    errors.py       códigos de erro e o status HTTP de cada um
    request_log.py  id e log de cada requisição
    routes/         uma pasta por recurso, com rotas e schemas
  tests/            pytest contra um Postgres de verdade
  scripts/          check e geração do openapi.json
  openapi.json      contrato da API, versionado
compose.yaml        API e banco
```

## Decisões

- **Configuração validada na partida.** Se faltar uma variável, a API não sobe e diz qual é. Sem isso, o erro só apareceria na primeira requisição que precisasse dela.
- **`/health/live` e `/health/ready` separados.** O primeiro diz se o processo está de pé, o segundo se ele consegue atender. Se o banco cair, reiniciar a API não resolve, então só o `ready` falha.
- **Testes com Postgres de verdade.** Um banco descartável sobe em contêiner a cada rodada. Transações e constraints vão proteger as regras de venda, e um mock não testaria nenhuma das duas.
- **Contrato versionado.** O `openapi.json` fica no repositório e o CI falha se ele não bater com o código. O front vai gerar o cliente tipado a partir dele.
- **Erros com código estável.** O cliente decide pelo código, como `DATABASE_UNAVAILABLE`, e o texto pode mudar sem quebrar ninguém.
- **SQLAlchemy síncrono.** É mais simples de ler e depurar, e o FastAPI roda essas rotas em threads. Para o volume de um PDV, o ganho do modo assíncrono não paga a complexidade.

## Licença

[MIT](LICENSE)
