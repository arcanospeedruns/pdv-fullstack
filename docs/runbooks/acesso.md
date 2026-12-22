# Acesso

## O gerente esqueceu a senha

Outro gerente troca em **Equipe**. Se não há outro:

1. Gere o hash da senha nova. O comando pergunta a senha e não a mostra:

   ```
   docker compose exec api python -c "from getpass import getpass; from pdv_api.passwords import hash_password; print(hash_password(getpass('Senha nova: ')))"
   ```

2. Abra o banco:

   ```
   docker compose exec db sh -c 'psql -U "$POSTGRES_USER" "$POSTGRES_DB"'
   ```

3. Grave o hash e derrube as sessões abertas, trocando `carla` pelo usuário:

   ```sql
   BEGIN;
   UPDATE users SET password_hash = 'cole o hash aqui', version = version + 1 WHERE username = 'carla';
   DELETE FROM user_sessions WHERE user_id = (SELECT id FROM users WHERE username = 'carla');
   COMMIT;
   ```

## "Muitas tentativas" no login

Passa sozinho em até 5 minutos. Para liberar antes, no banco:

```sql
DELETE FROM login_attempts WHERE username = 'carla';
```

## O login dá certo e volta para a tela de entrar

O navegador recusou o cookie, que só viaja em HTTPS ou localhost. Acontece ao abrir o PDV por HTTP em outro endereço, como o IP da máquina. Para testar assim, ponha `COOKIE_SECURE=false` no `.env` e suba de novo com `docker compose up`.
