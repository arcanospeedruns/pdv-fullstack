import { formatMoney } from "../lib/format";
import { type Cart, cartTotal, MAX_QUANTITY } from "./cart";

type Props = {
  cart: Cart;
  notice: string | null;
  onQuantity: (productId: number, quantity: number) => void;
  onClear: () => void;
  onPay: () => void;
};

export function CartPanel({ cart, notice, onQuantity, onClear, onPay }: Props) {
  const isEmpty = cart.items.length === 0;
  return (
    <aside className="cart" aria-label="Venda atual">
      <header>
        <h2>Venda atual</h2>
        {!isEmpty && (
          <button type="button" className="quiet" onClick={onClear}>
            Limpar
          </button>
        )}
      </header>
      {notice !== null && (
        <p className="notice" role="status">
          {notice}
        </p>
      )}

      {isEmpty ? (
        <p className="empty">Passe o leitor ou toque em um produto.</p>
      ) : (
        <ul className="cart-items">
          {cart.items.map((item) => (
            <li key={item.productId}>
              <span className="name">
                {item.name}
                <small>{formatMoney(item.unitPriceCents)} cada</small>
              </span>
              <span className="stepper">
                <button
                  type="button"
                  aria-label={`Tirar um ${item.name}`}
                  onClick={() => onQuantity(item.productId, item.quantity - 1)}
                >
                  −
                </button>
                <output aria-label={`Quantidade de ${item.name}`}>{item.quantity}</output>
                <button
                  type="button"
                  aria-label={`Mais um ${item.name}`}
                  disabled={item.quantity >= MAX_QUANTITY}
                  onClick={() => onQuantity(item.productId, item.quantity + 1)}
                >
                  +
                </button>
              </span>
              <strong>{formatMoney(item.unitPriceCents * item.quantity)}</strong>
            </li>
          ))}
        </ul>
      )}

      <footer>
        <p className="total">
          <span>Total</span>
          <strong>{formatMoney(cartTotal(cart))}</strong>
        </p>
        <button type="button" className="primary large" disabled={isEmpty} onClick={onPay}>
          Receber <kbd>F2</kbd>
        </button>
      </footer>
    </aside>
  );
}
