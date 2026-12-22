import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Payment, type PaymentMethod, type Sale, unwrap } from "../api/client";
import { Dialog } from "../components/Dialog";
import { ErrorMessage } from "../components/ErrorMessage";
import { MoneyInput } from "../components/MoneyInput";
import { formatMoney, PAYMENT_LABELS } from "../lib/format";
import type { Cart } from "./cart";
import { remainingCents, suggestedNotes } from "./payment";

type Props = {
  cart: Cart;
  totalCents: number;
  cashSessionId: number;
  onSold: (sale: Sale) => void;
  onError: (error: Error) => void;
  onClose: () => void;
};

const METHODS = Object.keys(PAYMENT_LABELS) as PaymentMethod[];
const MAX_PAYMENTS = 10;

export function PaymentDialog(props: Props) {
  const { cart, totalCents } = props;
  // Pagamentos já lançados. O último fica no formulário até finalizar.
  const [payments, setPayments] = useState<Payment[]>([]);
  const [method, setMethod] = useState<PaymentMethod>("CASH");
  const [amountCents, setAmountCents] = useState<number | null>(totalCents);

  const missing = remainingCents(totalCents, payments);
  const amount = amountCents ?? 0;
  const change = amount - missing;
  const isTooMuch = method !== "CASH" && change > 0;
  const isLast = change >= 0;

  const sell = useMutation({
    mutationFn: (allPayments: Payment[]) =>
      unwrap(
        api.POST("/sales", {
          body: {
            request_id: cart.requestId,
            cash_session_id: props.cashSessionId,
            // A API confere com o preço do cadastro e recusa se for diferente.
            expected_total_cents: totalCents,
            items: cart.items.map((item) => ({
              product_id: item.productId,
              quantity: item.quantity,
            })),
            payments: allPayments,
          },
        }),
      ),
    onSuccess: props.onSold,
    onError: props.onError,
  });

  function submit() {
    if (amount <= 0 || isTooMuch || sell.isPending) return;
    const payment: Payment = { method, amount_cents: amount };
    if (isLast) {
      sell.mutate([...payments, payment]);
      return;
    }
    setPayments([...payments, payment]);
    setAmountCents(missing - amount);
  }

  function removePayment(index: number) {
    const rest = payments.filter((_, position) => position !== index);
    setPayments(rest);
    setAmountCents(remainingCents(totalCents, rest));
  }

  return (
    // Durante o envio não fecha: a venda pode já ter sido gravada.
    <Dialog title="Receber" onClose={() => !sell.isPending && props.onClose()}>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          submit();
        }}
      >
        <p className="total">
          <span>{payments.length === 0 ? "Total" : "Falta"}</span>
          <strong>{formatMoney(missing)}</strong>
        </p>

        {payments.length > 0 && (
          <ul className="rows">
            {payments.map((payment, index) => (
              // biome-ignore lint/suspicious/noArrayIndexKey: a lista só tem posição, sem id próprio.
              <li key={index}>
                <span>{PAYMENT_LABELS[payment.method]}</span>
                <span>{formatMoney(payment.amount_cents)}</span>
                <button
                  type="button"
                  className="quiet"
                  disabled={sell.isPending}
                  onClick={() => removePayment(index)}
                >
                  Tirar
                </button>
              </li>
            ))}
          </ul>
        )}

        <fieldset className="methods" disabled={sell.isPending}>
          <legend>Forma de pagamento</legend>
          {METHODS.map((option) => (
            <label key={option}>
              <input
                type="radio"
                name="method"
                value={option}
                checked={method === option}
                onChange={() => {
                  setMethod(option);
                  setAmountCents(missing);
                }}
              />
              {PAYMENT_LABELS[option]}
            </label>
          ))}
        </fieldset>
        {method !== "CASH" && (
          <p className="simulation">Simulação: nenhuma cobrança é feita de verdade.</p>
        )}

        <label>
          {method === "CASH" ? "Valor entregue" : "Valor"}
          <MoneyInput
            cents={amountCents}
            onCents={setAmountCents}
            disabled={sell.isPending}
            data-autofocus
          />
        </label>
        {method === "CASH" && (
          <div className="notes">
            <button type="button" disabled={sell.isPending} onClick={() => setAmountCents(missing)}>
              Valor exato
            </button>
            {suggestedNotes(missing).map((note) => (
              <button
                key={note}
                type="button"
                disabled={sell.isPending}
                onClick={() => setAmountCents(note)}
              >
                {formatMoney(note)}
              </button>
            ))}
          </div>
        )}

        <p className="outcome" role="status">
          {isTooMuch
            ? "Cartão e Pix não podem passar do que falta."
            : isLast
              ? `Troco: ${formatMoney(change)}`
              : `Depois deste, ainda faltam ${formatMoney(-change)}`}
        </p>

        <ErrorMessage error={sell.error} />
        <button
          type="submit"
          className="primary large"
          disabled={
            amount <= 0 ||
            isTooMuch ||
            sell.isPending ||
            (!isLast && payments.length >= MAX_PAYMENTS - 1)
          }
        >
          {sell.isPending ? "Gravando…" : isLast ? "Finalizar venda" : "Adicionar pagamento"}
        </button>
      </form>
    </Dialog>
  );
}
