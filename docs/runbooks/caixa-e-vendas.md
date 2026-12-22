# Caixa e vendas

## O caixa não fecha

- **Entrou uma venda depois que o resumo abriu** (`VERSION_CONFLICT`): o resumo se atualiza. Confira o valor esperado e feche de novo.
- **Faltou ou sobrou dinheiro**: não impede o fechamento. A diferença fica gravada.
- **Quem abriu foi embora**: qualquer pessoa logada pode continuar no caixa e fechar. Fica gravado quem abriu e quem fechou.

Para ver os últimos fechamentos, entre como gerente e abra <http://localhost:8080/api/cash-sessions>. `difference_cents` é a diferença, em centavos: negativo é falta.

## Não sei se a venda foi gravada

Tente finalizar de novo, sem mudar o carrinho. A tela repete a venda com o mesmo `request_id`, e a API não grava duas vezes.

Se a tela avisar que a primeira tentativa foi gravada, confira antes de cobrar: entre como gerente e abra <http://localhost:8080/api/sales>, da mais nova para a mais antiga.

## Venda errada

O cancelamento ainda não existe. O que dá para fazer é devolver os itens ao estoque, em **Produtos**, com uma entrada e o número da venda no motivo. A venda continua no relatório e no valor esperado do caixa, então o dinheiro devolvido aparece como falta no fechamento.

## O estoque parece errado

Em **Produtos**, o botão **Estoque** mostra os últimos movimentos, com motivo e quem fez. Se a contagem na prateleira for outra, acerte com uma entrada ou saída.

O saldo tem que ser igual à soma dos movimentos. Para conferir todos, abra o banco:

```
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" "$POSTGRES_DB"'
```

```sql
SELECT p.id, p.name, p.stock_quantity, coalesce(sum(m.quantity_change), 0) AS history
FROM products p LEFT JOIN stock_movements m ON m.product_id = p.id
GROUP BY p.id
HAVING p.stock_quantity <> coalesce(sum(m.quantity_change), 0);
```

O normal é não voltar nenhuma linha. Se voltar, alguém mudou o saldo direto no banco.
