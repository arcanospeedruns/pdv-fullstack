import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Product, unwrap } from "../api/client";
import { stockMovementsQuery } from "../api/queries";
import { Dialog } from "../components/Dialog";
import { ErrorMessage } from "../components/ErrorMessage";
import { formatDateTime } from "../lib/format";

export function StockDialog({ product, onClose }: { product: Product; onClose: () => void }) {
  const queryClient = useQueryClient();
  const [requestId, setRequestId] = useState(() => crypto.randomUUID());
  const [direction, setDirection] = useState<1 | -1>(1);
  const [quantity, setQuantity] = useState("");
  const [reason, setReason] = useState("");
  const movements = useQuery(stockMovementsQuery(product.id));
  const stock = movements.data?.items[0]?.stock_after ?? product.stock_quantity;

  const move = useMutation({
    mutationFn: () =>
      unwrap(
        api.POST("/products/{product_id}/stock-movements", {
          params: { path: { product_id: product.id } },
          body: { request_id: requestId, quantity_change: direction * Number(quantity), reason },
        }),
      ),
    onSuccess: () => {
      // A janela continua aberta, e o próximo movimento é outra escrita.
      setRequestId(crypto.randomUUID());
      setQuantity("");
      setReason("");
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: ["products"] });
      queryClient.invalidateQueries({ queryKey: ["stock-movements", product.id] });
    },
  });

  return (
    <Dialog title={product.name} onClose={onClose}>
      <p className="total">
        <span>Em estoque</span>
        <strong>{stock}</strong>
      </p>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          move.mutate();
        }}
      >
        <fieldset className="methods">
          <legend>Movimento</legend>
          <label>
            <input
              type="radio"
              name="direction"
              checked={direction === 1}
              onChange={() => setDirection(1)}
            />
            Entrada
          </label>
          <label>
            <input
              type="radio"
              name="direction"
              checked={direction === -1}
              onChange={() => setDirection(-1)}
            />
            Saída
          </label>
        </fieldset>
        <label>
          Quantidade
          <input
            type="number"
            min={1}
            max={1_000_000}
            required
            value={quantity}
            onChange={(event) => setQuantity(event.target.value)}
          />
        </label>
        <label>
          Motivo
          <input
            required
            minLength={3}
            maxLength={200}
            placeholder={direction === 1 ? "Compra do fornecedor" : "Produto vencido"}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
          />
        </label>
        <ErrorMessage error={move.error} />
        <button type="submit" className="primary large" disabled={move.isPending}>
          {move.isPending ? "Gravando…" : direction === 1 ? "Dar entrada" : "Dar saída"}
        </button>
      </form>

      {movements.data !== undefined && movements.data.items.length > 0 && (
        <section>
          <h3>Últimos movimentos</h3>
          <ul className="rows">
            {movements.data.items.map((movement) => (
              <li key={movement.id}>
                <span>
                  {movement.reason}
                  <small>
                    {formatDateTime(movement.created_at)}
                    {movement.created_by_name && `, ${movement.created_by_name}`}
                  </small>
                </span>
                <strong>
                  {movement.quantity_change > 0 ? "+" : "−"}
                  {Math.abs(movement.quantity_change)}
                </strong>
              </li>
            ))}
          </ul>
        </section>
      )}
    </Dialog>
  );
}
