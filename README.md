# PDV Full Stack

Ponto de venda (PDV) em construção, como projeto pessoal de portfólio. A ideia é cobrir o fluxo de um caixa: produtos, estoque, abertura e fechamento de caixa, vendas e um serviço assíncrono ligado por fila.

![Tela de caixa, com os produtos à esquerda e a venda atual à direita](docs/telas/caixa.png)

## O que já existe

- Tela de caixa em React + TypeScript: busca por nome ou leitor de código de barras, pagamento dividido, troco e atalhos de teclado
- Login com dois perfis: o operador abre o caixa, vende e fecha; o gerente também cuida de produtos, estoque, relatório e equipe
- Caixa, venda e movimento de estoque guardam quem fez
- Tela de cadastro de produtos e estoque, e relatório do dia
- API em FastAPI ligada a um PostgreSQL, com verificação de saúde e log por requisição
- Cadastro e busca de produtos, com preço em centavos
- Estoque com histórico: toda entrada ou saída tem motivo, e o saldo nunca fica negativo
- Abertura e fechamento de caixa, com a diferença entre o dinheiro contado e o esperado
- Vendas com vários itens e mais de uma forma de pagamento, com troco e baixa de estoque. **Cartão e Pix são simulados**: nada é cobrado
- Recibo **simulado, sem valor fiscal**, gerado depois da venda por um segundo serviço, ligado por fila e com SQLite próprio
- Tudo sobe com Docker Compose
- Formato, lint, tipos, testes e contrato OpenAPI verificados por um comando em cada parte (API, recibos e tela), os mesmos que rodam no CI

## Como rodar

Você precisa do [Docker Desktop](https://docs.docker.com/get-started/get-docker/).

1. Copie `.env.example` para `.env` e troque as duas senhas:

   ```powershell
   Copy-Item .env.example .env
   ```

   No Linux ou macOS: `cp .env.example .env`

2. Suba tudo:

   ```
   docker compose up --build
   ```

3. Abra <http://localhost:8080> para usar o PDV. Na primeira vez, a tela pede para criar o gerente: escolha o usuário e a senha, não existe um padrão. Depois, em **Produtos**, cadastre um item e dê entrada no estoque, e abra o caixa. Para testar como operador, cadastre um em **Equipe**.

   No GitHub Codespaces, abra a porta **8080** na aba Portas.

   A API também fica em <http://localhost:8000/docs>, com a documentação, e <http://localhost:8000/health/ready> serve para confirmar que ela fala com o banco.

   As tabelas são criadas pelo serviço `migrate`, que roda as migrações e termina antes de a API subir.

   A fila tem um painel em <http://localhost:15672>, com o usuário e a senha dela que estão no `.env`.

Esqueceu a senha do gerente? Veja [docs/runbooks/acesso.md](docs/runbooks/acesso.md).

Se você já tinha um `.env` de antes da fila, acrescente `RABBITMQ_USER` e `RABBITMQ_PASSWORD`, como no `.env.example`.

Para atualizar os contêineres sozinhos a cada mudança no código, use `docker compose up --build --watch`. Para parar, `docker compose down`. Os dados continuam nos volumes.

As senhas do banco e da fila são gravadas na primeira vez que eles sobem. Trocar o `.env` depois não muda a senha do volume que já existe.

## Como verificar

Você precisa também do [uv](https://docs.astral.sh/uv/getting-started/installation/), que instala o Python e as dependências. Com o Docker aberto:

```
cd api
uv run scripts/check.py
```

O serviço de recibos tem o mesmo comando, em `receipts/`.

Para a tela, você precisa do [Node.js](https://nodejs.org) 24:

```
cd web
npm ci
npm run check
```

Para mexer na tela com atualização instantânea, deixe o Docker Compose no ar e rode `npm run dev` em `web/`.

Para corrigir o formato: `uv run ruff format .` em `api/` ou `receipts/`, `npm run format` em `web/`.

Para atualizar o contrato depois de mudar uma rota: `uv run scripts/openapi.py` em `api/` ou `receipts/`, e depois `npm run types` em `web/`.

Para mudar uma tabela, altere `models.py` e gere a migração com o banco no ar e a `DATABASE_URL` apontando para ele:

```
uv run alembic revision --autogenerate --rev-id 0006 -m "o que mudou"
```

Leia o arquivo gerado antes de usar. O Alembic não percebe tudo, como uma `CheckConstraint` nova em tabela que já existe.

## Arquitetura

```mermaid
flowchart LR
  tela[Tela] -->|venda| api[API]
  api -->|venda + evento, na mesma transação| pg[(PostgreSQL)]
  pg -->|eventos pendentes| pub[Publicador]
  pub --> fila[[RabbitMQ: receipts]]
  fila --> rec[Serviço de recibos]
  fila -->|desistiu| dead[[receipts.dead]]
  rec --> sqlite[(SQLite)]
  tela -->|recibo, com login conferido na API| rec
```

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
docs/runbooks/      o que fazer quando algo falha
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

## Decisões

- **Configuração validada na partida.** Se faltar uma variável, a API não sobe e diz qual é. Sem isso, o erro só apareceria na primeira requisição que precisasse dela.
- **`/health/live` e `/health/ready` separados.** O primeiro diz se o processo está de pé, o segundo se ele consegue atender. Se o banco cair, reiniciar a API não resolve, então só o `ready` falha.
- **Testes com Postgres de verdade.** Um banco descartável sobe em contêiner a cada rodada. Transações e constraints vão proteger as regras de venda, e um mock não testaria nenhuma das duas.
- **Contrato versionado.** O `openapi.json` fica no repositório e o CI falha se ele não bater com o código. O front gera os tipos do cliente a partir dele, e o CI também falha se eles ficarem para trás. Se um campo mudar na API, a tela nem compila.
- **Erros com código estável.** O cliente decide pelo código, como `DATABASE_UNAVAILABLE`, e o texto pode mudar sem quebrar ninguém.
- **SQLAlchemy síncrono.** É mais simples de ler e depurar, e o FastAPI roda essas rotas em threads. Para o volume de um PDV, o ganho do modo assíncrono não paga a complexidade.
- **Migração fora da partida da API.** Um serviço separado roda `alembic upgrade head` e a API espera ele terminar. Com várias cópias da API no ar, cada uma tentaria mudar as tabelas ao mesmo tempo.
- **Saldo e histórico juntos.** `products.stock_quantity` dá o saldo sem somar o histórico a cada busca, e `stock_movements` diz como se chegou nele. Os dois mudam na mesma transação.
- **Trava na linha do produto.** Movimentar o estoque usa `SELECT ... FOR UPDATE`. Dois caixas vendendo a última unidade entram em fila, e o segundo recebe `INSUFFICIENT_STOCK`. A constraint `stock_quantity >= 0` segura o caso de alguém mexer no banco por fora da API.
- **`request_id` em toda escrita.** Se a rede cair depois de gravar, o cliente repete com o mesmo `request_id` e recebe a resposta original, sem gravar de novo. Ele fica na mesma transação da escrita, então um não existe sem o outro. A limpeza dos antigos ainda não existe.
- **`expected_version` no cadastro, não no estoque.** Alterar um produto substitui os dados, e duas telas abertas poderiam se sobrescrever. Um movimento de estoque soma ou subtrai, então a ordem não importa e ele não mexe na versão.
- **Venda gravada de uma vez.** O carrinho fica na tela. A API recebe itens e pagamentos juntos e grava venda, estoque e caixa numa transação só: se um item não tem estoque, nada é gravado.
- **O preço vem do banco.** O cliente manda só produto e quantidade, mais o total que mostrou na tela. Se um preço mudou nesse meio tempo, a venda é recusada com `SALE_TOTAL_CHANGED` em vez de cobrar um valor que ninguém viu.
- **Nome e preço copiados no item.** Mudar o cadastro depois não muda uma venda antiga.
- **Travas sempre na mesma ordem.** A venda trava o caixa e depois os produtos, por id. Sem ordem fixa, duas vendas com os mesmos produtos poderiam ficar uma esperando a outra para sempre.
- **Venda sobe a versão do caixa.** Se entrar uma venda depois que o operador viu o resumo, o fechamento responde `VERSION_CONFLICT` e ele confere de novo.
- **Diferença no caixa não impede fechar.** Faltar ou sobrar dinheiro acontece. O contado e o esperado ficam gravados.
- **Um caixa aberto por número, garantido no banco.** Um índice único que só olha os caixas abertos resolve duas aberturas simultâneas.
- **Estoque na venda, recibo na fila.** O estoque decide se a venda pode acontecer, então baixa na hora, na mesma transação. O recibo pode atrasar sem prejuízo, então sai do caminho da venda.
- **Outbox.** Publicar direto da rota teria dois jeitos de dar errado: a venda grava e a fila está fora do ar, ou a mensagem sai e a venda é desfeita. O evento é gravado na transação da venda, e o publicador envia depois. Com a fila parada, o caixa continua vendendo.
- **Pelo menos uma vez, sem efeito duplicado.** O publicador só marca o evento depois da confirmação do RabbitMQ, e o serviço de recibos só confirma a mensagem depois do commit. Uma queda no meio repete a mensagem, e a chave da venda no SQLite faz a repetição não mudar nada.
- **O evento leva a venda inteira.** O serviço de recibos não consulta a API nem o banco dela, e funciona com os dois fora do ar.
- **Sessão no banco, token em cookie.** O cookie é `HttpOnly`: um script injetado na página não lê o token, como leria no `localStorage`. A sessão fica no Postgres, só com o hash do token, então sair, desativar alguém ou trocar a senha vale na hora. Um JWT valeria até vencer. O custo é uma consulta por requisição.
- **CSRF pelos headers do navegador.** O cookie vai sozinho em cada pedido, e outro site poderia se aproveitar disso. A API recusa escrita com `Sec-Fetch-Site` de outra origem e, sem ele, compara o `Origin` com o `Host`. A página não consegue forjar esses headers, então não há token para gerar e renovar. O cookie é também `SameSite=Strict`, como segunda barreira.
- **Permissão na API, não na tela.** A tela esconde o que o operador não usa, mas quem recusa é a API. Um teste percorre todas as rotas do contrato, sem login e como operador, e uma rota nova sem dono definido faz ele falhar.
- **Recibo atrás do mesmo login.** O serviço de recibos não conhece usuários. O nginx pergunta à API se a pessoa está logada antes de repassar. A porta 8001 direta não pede login, e por isso só abre na própria máquina.
- **Dois limites no login.** A API conta por usuário (5 em 5 minutos), no banco, e o nginx por endereço. O primeiro segura quem insiste numa conta, o segundo quem passa por várias. O lado ruim: dá para travar o login de alguém de propósito, por até 5 minutos.
- **Login errado não diz o que errou.** Usuário que não existe, senha errada e pessoa desativada recebem a mesma resposta, no mesmo tempo.
- **Primeiro gerente criado na tela.** Sem usuário padrão, não há senha no repositório nem para alguém esquecer de trocar. Só funciona com o banco sem ninguém, então crie antes de expor o endereço.
- **Sempre sobra um gerente ativo.** A regra trava os gerentes no banco, para dois não se rebaixarem ao mesmo tempo.
- **Retry e dead-letter na própria fila.** Falha passageira volta com espera crescente, até 5 vezes. Mensagem inválida nem tenta de novo. As duas terminam em `receipts.dead`, sem travar as seguintes. O passo a passo está em [docs/runbooks/mensageria.md](docs/runbooks/mensageria.md).
- **Contrato do evento testado dos dois lados.** A API compara o evento de uma venda com `contracts/sale.finished.json`, e o serviço de recibos lê o mesmo arquivo. Ele ignora campo que não conhece, para a API poder acrescentar um sem parar o outro lado.
- **SQLite nos recibos.** Um processo só grava, e a consulta é por chave. Um segundo Postgres seria mais um servidor para cuidar, e usar o da API ligaria os dois serviços pelas tabelas.
- **Código repetido entre os serviços.** O formato dos erros e o log por requisição existem nos dois. Um pacote comum evitaria a cópia, mas obrigaria a atualizar os dois juntos.
- **Eventos publicados ficam na outbox.** Servem para gerar um recibo de novo. A limpeza dos antigos ainda não existe.
- **Simulação no nome.** As formas de pagamento são `CASH`, `SIMULATED_CARD` e `SIMULATED_PIX`, então não dá para confundir uma simulação com cobrança de verdade, nem direto no banco.
- **Produto não é apagado, é desativado.** O histórico e as vendas vão continuar apontando para ele.
- **Tela e API na mesma origem.** O nginx serve a tela e repassa `/api` para a API. O navegador só conhece um endereço, então não precisa de CORS, e no Codespaces basta abrir uma porta. A API não libera nenhuma outra origem.
- **Uma intenção, um `request_id`.** Ele nasce com o carrinho ou com o formulário e vai igual em todas as tentativas. Por isso a tela pode repetir sozinha quando a resposta se perde, sem duplicar a venda.
- **Carrinho no `sessionStorage`.** Sobrevive a um F5 e à troca de tela, e cada aba tem o seu.
- **TanStack Query para os dados da API.** Cuida de cache, repetição e recarga depois de gravar. O resto é estado comum do React, sem biblioteca de estado global.
- **Dinheiro digitado em centavos.** Os dígitos entram pela direita, como em maquininha. Não existe dúvida entre ponto e vírgula, nem conta com número quebrado.
- **O dia do relatório segue o fuso da loja.** O banco guarda em UTC, e a venda das 22h em São Paulo já é do dia seguinte em UTC. O fuso vem de `STORE_TIMEZONE`, com `America/Sao_Paulo` como padrão.
- **Testes da tela trocam só a rede.** Componentes, cliente HTTP e repetições são os de verdade.
- **Busca diferencia acento.** "cafe" ainda não acha "Café". Fica para depois.
- **Estoque em unidades inteiras.** Produto vendido por peso fica fora por enquanto.

## Licença

[MIT](LICENSE)
