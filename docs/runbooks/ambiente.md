# Ambiente: subir, atualizar e guardar os dados

Os comandos rodam na raiz do repositório. Para ver o que está no ar: `docker compose ps -a`. O serviço `migrate` aparece como `Exited (0)`: ele cria as tabelas e termina.

## Não subiu

- **`copie .env.example para .env`** ou **`copie do .env.example para o .env`**: falta o `.env`, ou uma variável nele. Compare com o `.env.example`.
- **`port is already allocated`**: outro programa usa a porta 8000, 8001, 8080 ou 15672. Feche o programa ou troque o número do meio em `ports`, no `compose.yaml`.
- **`migrate didn't complete successfully`**: veja `docker compose logs migrate`. Se for `password authentication failed`, siga abaixo.

## Troquei a senha no `.env` e parou de funcionar

O banco e a fila gravam a senha na primeira vez que sobem. Trocar o `.env` depois não muda a que está no volume. Mude também lá dentro.

No banco, abra o `psql`, rode `\password`, digite a senha nova do `.env` e saia com `\q`:

```
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" "$POSTGRES_DB"'
```

Na fila, trocando `pdv` se o seu `RABBITMQ_USER` for outro:

```
docker compose exec rabbitmq rabbitmqctl change_password pdv SENHA_NOVA
```

Depois, `docker compose up -d`.

## Atualizar para uma versão nova

```
git pull
docker compose up --build
```

As migrações rodam sozinhas antes de a API subir. Faça uma cópia do banco antes.

## Copiar e restaurar o banco

```
docker compose exec db sh -c 'pg_dump -U "$POSTGRES_USER" -Fc -f /tmp/pdv.dump "$POSTGRES_DB"'
docker compose cp db:/tmp/pdv.dump pdv.dump
```

A cópia tem os dados de venda e os hashes de senha: não a ponha no Git.

Restaurar **substitui os dados atuais** pelos da cópia:

```
docker compose stop api publisher
docker compose cp pdv.dump db:/tmp/pdv.dump
docker compose exec db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --single-transaction /tmp/pdv.dump'
docker compose up -d
```

Os recibos ficam em outro banco e podem ser gerados de novo: veja [mensageria.md](mensageria.md).

## Começar do zero

`docker compose down --volumes` **apaga tudo**: produtos, vendas, pessoas e recibos.
