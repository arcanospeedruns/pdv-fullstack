import { useQuery } from "@tanstack/react-query";
import type { Sale } from "../api/client";
import { receiptQuery } from "../api/queries";
import { Dialog } from "../components/Dialog";
import { formatMoney, PAYMENT_LABELS } from "../lib/format";

export function SaleDoneDialog({ sale, onClose }: { sale: Sale; onClose: () => void }) {
  // Vem de outro serviço, pela fila. Se ele estiver fora do ar, a venda já está gravada e o caixa
  // segue com o resumo.
  const receipt = useQuery(receiptQuery(sale.id));

  return (
    <Dialog title={`Venda ${sale.id} finalizada`} onClose={onClose}>
      <p className="total">
        <span>Troco</span>
        <strong>{formatMoney(sale.change_cents)}</strong>
      </p>
      {receipt.data !== undefined ? (
        <pre className="receipt">{receipt.data.text}</pre>
      ) : (
        <>
          <SaleSummary sale={sale} />
          {receipt.isFetching ? (
            <p className="muted">Gerando o recibo…</p>
          ) : (
            <div className="receipt-late">
              <p>A venda está gravada, mas o recibo ainda não ficou pronto.</p>
              <button type="button" onClick={() => receipt.refetch()}>
                Buscar de novo
              </button>
            </div>
          )}
        </>
      )}
      <button type="button" className="primary large" onClick={onClose} data-autofocus>
        Próxima venda
      </button>
    </Dialog>
  );
}

function SaleSummary({ sale }: { sale: Sale }) {
  return (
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
  );
}
