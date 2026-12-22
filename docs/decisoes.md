# Decisões

O que foi escolhido em cada parte, por quê e o que ficou de fora. O resumo está no [README](../README.md).

## Venda, estoque e caixa

- **Venda gravada de uma vez.** O carrinho fica na tela. A API recebe itens e pagamentos juntos e grava venda, estoque e caixa numa transação só: se um item não tem estoque, nada é gravado.
- **O preço vem do banco.** O cliente manda só produto e quantidade, mais o total que mostrou na tela. Se um preço mudou nesse meio tempo, a venda é recusada com `SALE_TOTAL_CHANGED` em vez de cobrar um valor que ninguém viu.
- **Nome e preço copiados no item.** Mudar o cadastro depois não muda uma venda antiga.
- **Saldo e histórico juntos.** `products.stock_quantity` dá o saldo sem somar o histórico a cada busca, e `stock_movements` diz como se chegou nele. Os dois mudam na mesma transação.
- **Trava na linha do produto.** Movimentar o estoque usa `SELECT ... FOR UPDATE`. Dois caixas vendendo a última unidade entram em fila, e o segundo recebe `INSUFFICIENT_STOCK`. A constraint `stock_quantity >= 0` segura o caso de alguém mexer no banco por fora da API.
- **Travas sempre na mesma ordem.** A venda trava o caixa e depois os produtos, por id. Sem ordem fixa, duas vendas com os mesmos produtos poderiam ficar uma esperando a outra para sempre.
- **Venda sobe a versão do caixa.** Se entrar uma venda depois que o operador viu o resumo, o fechamento responde `VERSION_CONFLICT` e ele confere de novo.
- **Diferença no caixa não impede fechar.** Faltar ou sobrar dinheiro acontece. O contado e o esperado ficam gravados.
- **Um caixa aberto por número, garantido no banco.** Um índice único que só olha os caixas abertos resolve duas aberturas simultâneas.
- **Produto não é apagado, é desativado.** O histórico e as vendas continuam apontando para ele.
- **Estoque em unidades inteiras.** Produto vendido por peso fica fora por enquanto.
- **Simulação no nome.** As formas de pagamento são `CASH`, `SIMULATED_CARD` e `SIMULATED_PIX`, então não dá para confundir uma simulação com cobrança de verdade, nem direto no banco.

## Escritas repetidas e simultâneas

- **`request_id` em toda escrita.** Se a rede cair depois de gravar, o cliente repete com o mesmo `request_id` e recebe a resposta original, sem gravar de novo. Ele fica na mesma transação da escrita, então um não existe sem o outro. A limpeza dos antigos ainda não existe.
- **Uma intenção, um `request_id`.** Ele nasce com o carrinho ou com o formulário e vai igual em todas as tentativas. Por isso a tela pode repetir sozinha quando a resposta se perde, sem duplicar a venda.
- **`expected_version` no cadastro, não no estoque.** Alterar um produto substitui os dados, e duas telas abertas poderiam se sobrescrever. Um movimento de estoque soma ou subtrai, então a ordem não importa e ele não mexe na versão.

## Fila e recibo

- **Estoque na venda, recibo na fila.** O estoque decide se a venda pode acontecer, então baixa na hora, na mesma transação. O recibo pode atrasar sem prejuízo, então sai do caminho da venda.
- **Outbox.** Publicar direto da rota teria dois jeitos de dar errado: a venda grava e a fila está fora do ar, ou a mensagem sai e a venda é desfeita. O evento é gravado na transação da venda, e o publicador envia depois. Com a fila parada, o caixa continua vendendo.
- **Pelo menos uma vez, sem efeito duplicado.** O publicador só marca o evento depois da confirmação do RabbitMQ, e o serviço de recibos só confirma a mensagem depois do commit. Uma queda no meio repete a mensagem, e a chave da venda no SQLite faz a repetição não mudar nada.
- **O evento leva a venda inteira.** O serviço de recibos não consulta a API nem o banco dela, e funciona com os dois fora do ar.
- **Retry e dead-letter na própria fila.** Falha passageira volta com espera crescente, até 5 vezes. Mensagem inválida nem tenta de novo. As duas terminam em `receipts.dead`, sem travar as seguintes. O passo a passo está em [runbooks/mensageria.md](runbooks/mensageria.md).
- **Contrato do evento testado dos dois lados.** A API compara o evento de uma venda com `contracts/sale.finished.json`, e o serviço de recibos lê o mesmo arquivo. Ele ignora campo que não conhece, para a API poder acrescentar um sem parar o outro lado.
- **SQLite nos recibos.** Um processo só grava, e a consulta é por chave. Um segundo Postgres seria mais um servidor para cuidar, e usar o da API ligaria os dois serviços pelas tabelas.
- **Código repetido entre os serviços.** O formato dos erros e o log por requisição existem nos dois. Um pacote comum evitaria a cópia, mas obrigaria a atualizar os dois juntos.
- **Eventos publicados ficam na outbox.** Servem para gerar um recibo de novo. A limpeza dos antigos ainda não existe.

## Login e segurança

- **Sessão no banco, token em cookie.** O cookie é `HttpOnly`: um script injetado na página não lê o token, como leria no `localStorage`. A sessão fica no Postgres, só com o hash do token, então sair, desativar alguém ou trocar a senha vale na hora. Um JWT valeria até vencer. O custo é uma consulta por requisição.
- **CSRF pelos headers do navegador.** O cookie vai sozinho em cada pedido, e outro site poderia se aproveitar disso. A API recusa escrita com `Sec-Fetch-Site` de outra origem e, sem ele, compara o `Origin` com o `Host`. A página não consegue forjar esses headers, então não há token para gerar e renovar. O cookie é também `SameSite=Strict`, como segunda barreira.
- **Permissão na API, não na tela.** A tela esconde o que o operador não usa, mas quem recusa é a API. Um teste percorre todas as rotas do contrato, sem login e como operador, e uma rota nova sem dono definido faz ele falhar.
- **Recibo atrás do mesmo login.** O serviço de recibos não conhece usuários. O nginx pergunta à API se a pessoa está logada antes de repassar. A porta 8001 direta não pede login, e por isso só abre na própria máquina.
- **Dois limites no login.** A API conta por usuário (5 em 5 minutos), no banco, e o nginx por endereço. O primeiro segura quem insiste numa conta, o segundo quem passa por várias. O lado ruim: dá para travar o login de alguém de propósito, por até 5 minutos.
- **Login errado não diz o que errou.** Usuário que não existe, senha errada e pessoa desativada recebem a mesma resposta, no mesmo tempo.
- **Primeiro gerente criado na tela.** Sem usuário padrão, não há senha no repositório nem para alguém esquecer de trocar. Só funciona com o banco sem ninguém, então crie antes de expor o endereço.
- **Sempre sobra um gerente ativo.** A regra trava os gerentes no banco, para dois não se rebaixarem ao mesmo tempo.

## API e banco

- **Configuração validada na partida.** Se faltar uma variável, a API não sobe e diz qual é. Sem isso, o erro só apareceria na primeira requisição que precisasse dela.
- **`/health/live` e `/health/ready` separados.** O primeiro diz se o processo está de pé, o segundo se ele consegue atender. Se o banco cair, reiniciar a API não resolve, então só o `ready` falha.
- **Contrato versionado.** O `openapi.json` fica no repositório e o CI falha se ele não bater com o código. O front gera os tipos do cliente a partir dele, e o CI também falha se eles ficarem para trás. Se um campo mudar na API, a tela nem compila.
- **Erros com código estável.** O cliente decide pelo código, como `DATABASE_UNAVAILABLE`, e o texto pode mudar sem quebrar ninguém.
- **SQLAlchemy síncrono.** É mais simples de ler e depurar, e o FastAPI roda essas rotas em threads. Para o volume de um PDV, o ganho do modo assíncrono não paga a complexidade.
- **Migração fora da partida da API.** Um serviço separado roda `alembic upgrade head` e a API espera ele terminar. Com várias cópias da API no ar, cada uma tentaria mudar as tabelas ao mesmo tempo.
- **Testes com Postgres de verdade.** Um banco descartável sobe em contêiner a cada rodada. Transações e constraints protegem as regras de venda, e um mock não testaria nenhuma das duas.

## Tela

- **Tela e API na mesma origem.** O nginx serve a tela e repassa `/api` para a API. O navegador só conhece um endereço, então não precisa de CORS, e no Codespaces basta abrir uma porta. A API não libera nenhuma outra origem.
- **Carrinho no `sessionStorage`.** Sobrevive a um F5 e à troca de tela, e cada aba tem o seu.
- **TanStack Query para os dados da API.** Cuida de cache, repetição e recarga depois de gravar. O resto é estado comum do React, sem biblioteca de estado global.
- **Dinheiro digitado em centavos.** Os dígitos entram pela direita, como em maquininha. Não existe dúvida entre ponto e vírgula, nem conta com número quebrado.
- **O dia do relatório segue o fuso da loja.** O banco guarda em UTC, e a venda das 22h em São Paulo já é do dia seguinte em UTC. O fuso vem de `STORE_TIMEZONE`, com `America/Sao_Paulo` como padrão.
- **Testes da tela trocam só a rede.** Componentes, cliente HTTP e repetições são os de verdade.
- **Busca diferencia acento.** "cafe" ainda não acha "Café". Fica para depois.
