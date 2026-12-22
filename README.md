# PDV Full Stack

[![CI](https://github.com/arcanospeedruns/pdv-fullstack/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/arcanospeedruns/pdv-fullstack/actions/workflows/ci.yml)

Ponto de venda com produtos, estoque, caixa, vendas e recibo. Projeto pessoal em Python, React e TypeScript.

![Tela de caixa, com os produtos à esquerda e a venda atual à direita](docs/telas/caixa.png)

## O que faz

- **Caixa**: busca por nome ou leitor de código de barras, pagamento dividido, troco e atalhos de teclado
- **Abertura e fechamento**: compara o dinheiro contado com o esperado e registra a diferença
- **Produtos e estoque**: toda entrada ou saída tem motivo, e o saldo nunca fica negativo
- **Relatório do dia**: vendas por hora, formas de pagamento e mais vendidos
- **Equipe**: o operador vende, o gerente também cuida de produtos, relatório e pessoas

> **Cartão, Pix e recibo são simulados.** Nada é cobrado, e o recibo não tem valor fiscal.

| Pagamento | Recibo |
| --- | --- |
| ![Pagamento em dinheiro, com o troco](docs/telas/pagamento.png) | ![Recibo simulado da venda](docs/telas/recibo.png) |
| **Produtos** | **Relatório** |
| ![Lista de produtos com preço e estoque](docs/telas/produtos.png) | ![Relatório do dia, com gráfico de vendas por hora](docs/telas/relatorio.png) |

## Como rodar

Você precisa do [Docker Desktop](https://docs.docker.com/get-started/get-docker/) e do Git.

1. Baixe o projeto e crie o `.env`:

   ```
   git clone https://github.com/arcanospeedruns/pdv-fullstack.git
   cd pdv-fullstack
   cp .env.example .env
   ```

2. No `.env`, troque as duas senhas. Use só letras, números, `-` e `_`.

3. Suba tudo:

   ```
   docker compose up --build
   ```

4. Abra <http://localhost:8080> e crie o gerente. Não existe usuário padrão.

5. Em **Produtos**, cadastre um item e dê entrada no estoque. Em **Caixa**, abra o caixa e faça a primeira venda.

Para testar como operador, cadastre um em **Equipe**. A documentação da API fica em <http://localhost:8000/docs>.

Para parar, `docker compose down`: os dados continuam guardados. Se algo não subir, veja [docs/runbooks/ambiente.md](docs/runbooks/ambiente.md).

## Arquitetura

```mermaid
%%{init: {"theme": "base", "themeVariables": {"primaryColor": "#f3e8fb", "primaryBorderColor": "#8f35c2", "primaryTextColor": "#1c1b1f", "lineColor": "#a65bd1", "edgeLabelBackground": "#ffffff", "tertiaryTextColor": "#1c1b1f"}}}%%
flowchart LR
  tela["Tela<br>React"] -->|venda| api["API<br>FastAPI"]
  api -->|"venda e evento,<br>juntos"| pg[("PostgreSQL")]
  pg -->|publicador| fila[["RabbitMQ"]]
  fila --> rec["Serviço<br>de recibos"]
  rec --> sqlite[("SQLite")]
```

A venda grava estoque, caixa, pagamentos e o evento do recibo numa transação só. O publicador lê os eventos pendentes e manda para a fila. O recibo sai depois: se a fila ou o serviço de recibos cair, o caixa continua vendendo e o recibo chega quando voltarem.

| Parte | Tecnologias |
| --- | --- |
| [`api/`](api) | Python 3.13, FastAPI, SQLAlchemy, Alembic, PostgreSQL |
| [`receipts/`](receipts) | Python 3.13, FastAPI, RabbitMQ, SQLite |
| [`web/`](web) | React, TypeScript, Vite, TanStack Query |
| Testes e CI | pytest, Testcontainers, Vitest, Ruff, mypy, Biome, GitHub Actions |

## Principais decisões

- **Outbox.** O evento do recibo é gravado na transação da venda e publicado depois. Não existe venda sem evento, nem evento de venda desfeita.
- **Repetir não duplica.** Toda escrita leva um `request_id`. Se a rede cair e a tela tentar de novo, a API devolve a resposta original. O serviço de recibos também aceita mensagem repetida.
- **Dois caixas, uma unidade.** A venda trava a linha do produto. Quem chega depois recebe "sem estoque", e uma constraint no banco garante que o saldo não fica negativo.
- **O preço vem do banco.** Se mudou depois que a tela mostrou, a venda é recusada em vez de cobrar um valor que ninguém viu.
- **Tipos gerados do contrato.** O front usa os tipos do `openapi.json`, e o CI falha se API, contrato e tela não baterem.
- **Sessão no banco, em cookie `HttpOnly`.** Sair, trocar a senha ou desativar alguém vale na hora.

As outras, com o que ficou de fora em cada uma, estão em [docs/decisoes.md](docs/decisoes.md).

## Testes

Os testes da API e dos recibos usam PostgreSQL e RabbitMQ de verdade, em contêineres descartáveis. Eles cobrem também vendas simultâneas, estoque insuficiente, mensagem repetida e permissões.

```
cd api
uv run scripts/check.py
```

Os comandos das outras partes e o mapa do código estão em [docs/desenvolvimento.md](docs/desenvolvimento.md).

## Próximos passos

- Cancelamento de venda e retirada de dinheiro do caixa, com motivo e registro de quem fez
- Testes de ponta a ponta no navegador
- Busca que ignore acento
- Tela para rever recibos antigos
- Limpeza dos eventos já publicados e das respostas guardadas para repetição

## Documentação

- [Decisões](docs/decisoes.md)
- [Desenvolvimento e mapa do código](docs/desenvolvimento.md)
- Quando algo falha: [ambiente](docs/runbooks/ambiente.md), [caixa e vendas](docs/runbooks/caixa-e-vendas.md), [mensageria](docs/runbooks/mensageria.md) e [acesso](docs/runbooks/acesso.md)

## Licença

[MIT](LICENSE)
