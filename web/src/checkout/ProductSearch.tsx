import { useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useEffect, useRef, useState } from "react";
import type { Product } from "../api/client";
import { productsQuery } from "../api/queries";
import { ErrorMessage, LoadError } from "../components/ErrorMessage";
import { formatMoney } from "../lib/format";
import { useDebounced } from "../lib/useDebounced";

const LIMIT = 50;

export function ProductSearch({ onAdd }: { onAdd: (product: Product) => void }) {
  const queryClient = useQueryClient();
  const input = useRef<HTMLInputElement>(null);
  const [term, setTerm] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const search = useDebounced(term.trim(), 200);
  const products = useQuery(productsQuery({ search, limit: LIMIT }));

  // O leitor funciona mesmo com o foco em outro botão. Sem isso, o código se perderia e o Enter
  // do leitor apertaria esse botão.
  useEffect(() => {
    const focusOnType = (event: KeyboardEvent) => {
      const isText = event.key.length === 1 && event.key !== " ";
      const isShortcut = event.ctrlKey || event.metaKey || event.altKey;
      const isBusy =
        event.target instanceof HTMLInputElement || document.querySelector("dialog[open]");
      if (isText && !isShortcut && !isBusy) input.current?.focus();
    };
    window.addEventListener("keydown", focusOnType);
    return () => window.removeEventListener("keydown", focusOnType);
  }, []);

  function add(product: Product) {
    setError(null);
    if (product.stock_quantity <= 0) {
      setMessage(`${product.name} está sem estoque.`);
      return;
    }
    setMessage(null);
    onAdd(product);
  }

  /**
   * O leitor de código de barras age como um teclado: digita o código e dá Enter.
   * O campo é limpo antes da resposta, senão o próximo código seria escrito no fim deste.
   */
  async function handleEnter(event: FormEvent) {
    event.preventDefault();
    const typed = term.trim();
    if (typed === "") return;
    setTerm("");
    const restoreTerm = () => setTerm((current) => (current === "" ? typed : current));
    try {
      const { items } = await queryClient.fetchQuery(
        productsQuery({ search: typed, limit: LIMIT }),
      );
      const found =
        items.find((product) => product.code === typed.toUpperCase()) ??
        (items.length === 1 ? items[0] : undefined);
      if (found !== undefined) {
        add(found);
        return;
      }
      setError(null);
      setMessage(
        items.length === 0
          ? `Nada encontrado para "${typed}".`
          : "Mais de um produto. Escolha na lista.",
      );
      if (items.length > 0) restoreTerm();
    } catch (cause) {
      setMessage(null);
      setError(cause as Error);
      restoreTerm();
    }
  }

  return (
    <div className="product-search">
      <form onSubmit={handleEnter}>
        <input
          ref={input}
          type="search"
          aria-label="Buscar produto"
          placeholder="Nome ou código de barras"
          maxLength={120}
          autoComplete="off"
          // biome-ignore lint/a11y/noAutofocus: no caixa, o leitor de código precisa do campo pronto.
          autoFocus
          value={term}
          onChange={(event) => setTerm(event.target.value)}
        />
      </form>
      <p className="search-message" role="status">
        {message}
      </p>
      <ErrorMessage error={error} />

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
        <ul className="product-list">
          {products.data.items.map((product) => (
            <li key={product.id}>
              <button
                type="button"
                disabled={product.stock_quantity <= 0}
                onClick={() => {
                  add(product);
                  input.current?.focus();
                }}
              >
                <span className="name">{product.name}</span>
                <span className="price">{formatMoney(product.price_cents)}</span>
                <small>
                  {product.stock_quantity > 0
                    ? `${product.stock_quantity} em estoque`
                    : "Sem estoque"}
                </small>
              </button>
            </li>
          ))}
        </ul>
      )}
      {products.data !== undefined && products.data.total > products.data.items.length && (
        <p className="muted">
          Mostrando {products.data.items.length} de {products.data.total}. Busque para achar os
          outros.
        </p>
      )}
    </div>
  );
}
