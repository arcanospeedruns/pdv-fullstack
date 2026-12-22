# Mensageria: o recibo não chegou

A venda nunca depende da fila. Se um recibo faltar, a venda está gravada e o recibo pode ser gerado de novo. Os comandos rodam na raiz do repositório, com o Docker Compose no ar.

## Onde o evento parou

O caminho é: `outbox_events` (Postgres), fila `receipts` (RabbitMQ), `receipts.db` (SQLite).

**1. Há eventos que não saíram do banco?**

```
docker compose exec db sh -c 'psql -U $POSTGRES_USER -d $POSTGRES_DB -c "SELECT id, type, created_at FROM outbox_events WHERE published_at IS NULL"'
```

Se há, e o número não cai, o problema é a publicação. Veja `docker compose logs publisher`:

- `AMQPConnectionError`: o RabbitMQ está fora do ar.
- `sem fila de destino`: o serviço de recibos nunca subiu, e é ele que cria a fila. O evento continua no banco.
- `OperationalError`: o Postgres está fora do ar.

**2. Há mensagens nas filas?**

```
docker compose exec rabbitmq rabbitmqctl list_queues name messages consumers
```

Também dá para ver no painel, em <http://localhost:15672>, com o usuário e a senha da fila que estão no `.env`.

- `receipts` cheia e sem consumidor: o serviço de recibos caiu. Quando voltar, ele lê tudo.
- `receipts` cheia e com consumidor: as mensagens estão esperando uma nova tentativa. Veja `docker compose logs receipts`.
- `receipts.dead` com mensagens: o serviço desistiu. Siga abaixo.

## Mensagem na dead-letter

Vai para `receipts.dead` a mensagem inválida, na hora, e a que falhou na primeira entrega e em mais 5 tentativas, com espera de 5 a 25 segundos entre elas. O motivo está em `docker compose logs receipts`.

1. Corrija a causa.
2. Publique de novo os eventos sem recibo. Eles continuam na outbox. Para a venda 31:

   ```
   docker compose exec db sh -c 'psql -U $POSTGRES_USER -d $POSTGRES_DB -c "UPDATE outbox_events SET published_at = NULL WHERE (payload->>'"'sale_id'"')::bigint = 31"'
   ```

   Repetir um evento que já tem recibo não muda nada.
3. Confira que o recibo apareceu e esvazie a dead-letter:

   ```
   docker compose exec rabbitmq rabbitmqctl purge_queue receipts.dead
   ```

## Perdi o arquivo dos recibos

Marque todos os eventos como não publicados, com o mesmo `UPDATE` sem o `WHERE`. Os recibos são gerados de novo, iguais.

## Mudar um argumento da fila

O RabbitMQ não muda uma fila que já existe: o serviço ficaria repetindo `ChannelClosedByBroker` no log. Com a fila vazia, apague com `docker compose exec rabbitmq rabbitmqctl delete_queue receipts` e reinicie o serviço de recibos, que cria a nova.
