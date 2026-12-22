import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Product, unwrap } from "../api/client";
import { Dialog } from "../components/Dialog";
import { ErrorMessage } from "../components/ErrorMessage";
import { MoneyInput } from "../components/MoneyInput";

type Props = {
  /** Nulo para cadastrar um produto novo. */
  product: Product | null;
  onSaved: (product: Product) => void;
  onClose: () => void;
};

export function ProductDialog({ product, onSaved, onClose }: Props) {
  const queryClient = useQueryClient();
  // Um formulário aberto é uma intenção de gravar: o mesmo id vale para todas as tentativas dele.
  const [requestId] = useState(() => crypto.randomUUID());
  const [code, setCode] = useState(product?.code ?? "");
  const [name, setName] = useState(product?.name ?? "");
  const [priceCents, setPriceCents] = useState(product?.price_cents ?? null);
  const [active, setActive] = useState(product?.active ?? true);

  const save = useMutation({
    mutationFn: (price: number) => {
      const fields = { request_id: requestId, code, name, price_cents: price };
      if (product === null) return unwrap(api.POST("/products", { body: fields }));
      return unwrap(
        api.PUT("/products/{product_id}", {
          params: { path: { product_id: product.id } },
          body: { ...fields, active, expected_version: product.version },
        }),
      );
    },
    onSuccess: onSaved,
    // Também no erro: se outra pessoa mudou o produto, a lista atrás já mostra os dados novos.
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["products"] }),
  });

  return (
    <Dialog title={product === null ? "Novo produto" : "Editar produto"} onClose={onClose}>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          if (priceCents) save.mutate(priceCents);
        }}
      >
        <label>
          Nome
          <input
            required
            maxLength={120}
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        </label>
        <label>
          Código
          <input
            required
            maxLength={32}
            pattern="[0-9A-Z\-]+"
            title="Letras, números e hífen"
            autoComplete="off"
            value={code}
            onChange={(event) => setCode(event.target.value.toUpperCase())}
          />
          <small>Código de barras ou um código seu, como CAFE-P.</small>
        </label>
        <label>
          Preço
          <MoneyInput required cents={priceCents} onCents={setPriceCents} />
        </label>
        {product !== null && (
          <label className="check">
            <input
              type="checkbox"
              checked={active}
              onChange={(event) => setActive(event.target.checked)}
            />
            À venda no caixa
          </label>
        )}
        <ErrorMessage error={save.error} />
        <button type="submit" className="primary large" disabled={!priceCents || save.isPending}>
          {save.isPending ? "Salvando…" : "Salvar"}
        </button>
      </form>
    </Dialog>
  );
}
