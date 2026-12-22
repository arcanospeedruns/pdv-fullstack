import type { Sale } from "../api/client";
import { Dialog } from "../components/Dialog";
import { formatMoney, PAYMENT_LABELS } from "../lib/format";

export function SaleDoneDialog({ sale, onClose }: { sale: Sale; onClose: () => void }) {
  return (
    <Dialog title={`Venda ${sale.id} finalizada`} onClose={onClose}>
      <p className="total">
        <span>Troco</span>
        <strong>{formatMoney(sale.change_cents)}</strong>
      </p>
      <dl className="summary">
        <div>
          <dt>Total da venda</dt>
          <dd>{formatMoney(sale.total_cents)}</dd>
        </div>
        {sale.payments.map((payment, index) => (
          // biome-ignore lint/suspicious/noArrayIndexKey: a venda gravada não muda.
          <div key={index}>
            <dt>{PAYMENT_LABELS[payment.method]}</dt>
            <dd>{formatMoney(payment.amount_cents)}</dd>
          </div>
        ))}
      </dl>
      <button type="button" className="primary large" onClick={onClose} data-autofocus>
        Próxima venda
      </button>
    </Dialog>
  );
}
