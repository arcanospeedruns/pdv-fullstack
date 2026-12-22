import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, type CashSession, unwrap } from "../api/client";
import { Dialog } from "../components/Dialog";
import { ErrorMessage } from "../components/ErrorMessage";
import { MoneyInput } from "../components/MoneyInput";
import { formatMoney, PAYMENT_LABELS } from "../lib/format";

type Props = {
  session: CashSession;
  onClosed: (session: CashSession) => void;
  onClose: () => void;
};

export function CloseCashDialog({ session, onClosed, onClose }: Props) {
  const queryClient = useQueryClient();
  const [requestId] = useState(() => crypto.randomUUID());
  const [countedCents, setCountedCents] = useState<number | null>(null);

  const close = useMutation({
    mutationFn: (counted: number) =>
      unwrap(
        api.POST("/cash-sessions/{cash_session_id}/close", {
          params: { path: { cash_session_id: session.id } },
          body: {
            request_id: requestId,
            // A versão do resumo que está na tela. Se entrou outra venda, a API recusa.
            expected_version: session.version,
            counted_cents: counted,
          },
        }),
      ),
    onSuccess: onClosed,
    // Se foi conflito, o resumo abaixo se atualiza sozinho com a venda nova.
    onError: () => queryClient.invalidateQueries({ queryKey: ["cash-sessions"] }),
  });

  const difference = countedCents === null ? null : countedCents - session.expected_cents;

  return (
    <Dialog title={`Fechar caixa ${session.register_number}`} onClose={onClose}>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          if (countedCents !== null) close.mutate(countedCents);
        }}
      >
        <dl className="summary">
          <div>
            <dt>Vendas</dt>
            <dd>{session.sales_count}</dd>
          </div>
          <div>
            <dt>{PAYMENT_LABELS.SIMULATED_CARD}</dt>
            <dd>{formatMoney(session.simulated_card_sales_cents)}</dd>
          </div>
          <div>
            <dt>{PAYMENT_LABELS.SIMULATED_PIX}</dt>
            <dd>{formatMoney(session.simulated_pix_sales_cents)}</dd>
          </div>
          <div>
            <dt>Fundo de troco</dt>
            <dd>{formatMoney(session.opening_cents)}</dd>
          </div>
          <div>
            <dt>Vendas em dinheiro</dt>
            <dd>{formatMoney(session.cash_sales_cents)}</dd>
          </div>
          <div className="strong">
            <dt>Deve haver na gaveta</dt>
            <dd>{formatMoney(session.expected_cents)}</dd>
          </div>
        </dl>
        <label>
          Dinheiro contado na gaveta
          <MoneyInput cents={countedCents} onCents={setCountedCents} data-autofocus />
        </label>
        <p className="outcome" role="status">
          {difference === null
            ? "Uma diferença não impede de fechar. Ela fica registrada."
            : difference === 0
              ? "Bateu certinho."
              : `${difference < 0 ? "Faltam" : "Sobram"} ${formatMoney(Math.abs(difference))}. A diferença fica registrada.`}
        </p>
        <ErrorMessage error={close.error} />
        <button
          type="submit"
          className="primary large"
          disabled={countedCents === null || close.isPending}
        >
          {close.isPending ? "Fechando…" : "Fechar caixa"}
        </button>
      </form>
    </Dialog>
  );
}
