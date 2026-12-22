import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import type { Product } from "../api/client";
import { productsQuery } from "../api/queries";
import { LoadError } from "../components/ErrorMessage";
import { formatMoney } from "../lib/format";
import { useDebounced } from "../lib/useDebounced";
import { ProductDialog } from "./ProductDialog";
import { StockDialog } from "./StockDialog";

const PAGE_SIZE = 20;

type OpenDialog =
  { kind: "create" } | { kind: "edit"; product: Product } | { kind: "stock"; product: Product };

export function ProductsPage() {
  const [term, setTerm] = useState("");
  const [includeInactive, setIncludeInactive] = useState(false);
  const [page, setPage] = useState(0);
  const [dialog, setDialog] = useState<OpenDialog | null>(null);
  const search = useDebounced(term.trim(), 200);
  const products = useQuery(
    productsQuery({
      search,
      include_inactive: includeInactive,
      limit: PAGE_SIZE,
      offset: page * PAGE_SIZE,
    }),
  );
  const total = products.data?.total ?? 0;
  const lastPage = Math.max(0, Math.ceil(total / PAGE_SIZE) - 1);

  return (
    <div className="page">
      <header className="page-header">
        <h1>Produtos</h1>
        <button type="button" className="primary" onClick={() => setDialog({ kind: "create" })}>
          Novo produto
        </button>
      </header>

      <div className="filters">
        <input
          type="search"
          aria-label="Buscar produto"
          placeholder="Nome ou código"
          maxLength={120}
          value={term}
          onChange={(event) => {
            setTerm(event.target.value);
            setPage(0);
          }}
        />
        <label className="check">
          <input
            type="checkbox"
            checked={includeInactive}
            onChange={(event) => {
              setIncludeInactive(event.target.checked);
              setPage(0);
            }}
          />
          Mostrar fora de venda
        </label>
      </div>

      {products.data === undefined ? (
        products.isError ? (
          <LoadError onRetry={() => products.refetch()} />
        ) : (
          <p className="empty">Carregando…</p>
        )
      ) : products.data.items.length === 0 ? (
        <p className="empty">
          {search === ""
            ? "Nenhum produto cadastrado ainda."
            : "Nenhum produto com esse nome ou código."}
        </p>
      ) : (
        <div className="table-scroll card">
          <table>
            <thead>
              <tr>
                <th>Produto</th>
                <th>Código</th>
                <th className="number">Preço</th>
                <th className="number">Estoque</th>
                <th>
                  <span className="sr-only">Ações</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {products.data.items.map((product) => (
                <tr key={product.id}>
                  <td className="name">
                    {product.name}
                    {!product.active && <span className="tag">Fora de venda</span>}
                  </td>
                  <td className="code muted">{product.code}</td>
                  <td className="number">{formatMoney(product.price_cents)}</td>
                  <td className="stock number">
                    {product.stock_quantity === 0 ? (
                      <span className="tag">Sem estoque</span>
                    ) : (
                      product.stock_quantity
                    )}
                  </td>
                  <td className="actions">
                    <button
                      type="button"
                      aria-label={`Estoque de ${product.name}`}
                      onClick={() => setDialog({ kind: "stock", product })}
                    >
                      Estoque
                    </button>
                    <button
                      type="button"
                      aria-label={`Editar ${product.name}`}
                      onClick={() => setDialog({ kind: "edit", product })}
                    >
                      Editar
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {total > PAGE_SIZE && (
        <nav className="pager" aria-label="Páginas">
          <button type="button" disabled={page === 0} onClick={() => setPage(page - 1)}>
            Anterior
          </button>
          <span>
            Página {page + 1} de {lastPage + 1}
          </span>
          <button type="button" disabled={page >= lastPage} onClick={() => setPage(page + 1)}>
            Próxima
          </button>
        </nav>
      )}

      {dialog?.kind === "create" && (
        // Produto novo nasce sem estoque, então a próxima janela já é a de entrada.
        <ProductDialog
          product={null}
          onSaved={(product) => setDialog({ kind: "stock", product })}
          onClose={() => setDialog(null)}
        />
      )}
      {dialog?.kind === "edit" && (
        <ProductDialog
          product={dialog.product}
          onSaved={() => setDialog(null)}
          onClose={() => setDialog(null)}
        />
      )}
      {dialog?.kind === "stock" && (
        <StockDialog product={dialog.product} onClose={() => setDialog(null)} />
      )}
    </div>
  );
}
