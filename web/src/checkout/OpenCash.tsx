import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, type CashSession, unwrap } from "../api/client";
import { ErrorMessage } from "../components/ErrorMessage";
import { MoneyInput } from "../components/MoneyInput";
import { formatMoney, formatTime } from "../lib/format";

type Props = {
  openSessions: CashSession[];
  closed: CashSession | null;
  notice: string | null;
  onChoose: (register: number) => void;
};

export function OpenCash({ openSessions, closed, notice, onChoose }: Props) {
  const queryClient = useQueryClient();
  const [requestId] = useState(() => crypto.randomUUID());
  const [register, setRegister] = useState("1");
  const [openingCents, setOpeningCents] = useState<number | null>(null);

  const open = useMutation({
    mutationFn: () =>
      unwrap(
        api.POST("/cash-sessions", {
          body: {
            request_id: requestId,
            register_number: Number(register),
            opening_cents: openingCents ?? 0,
          },
        }),
      ),
    onSuccess: async (session) => {
      await queryClient.invalidateQueries({ queryKey: ["cash-sessions"] });
      onChoose(session.register_number);
    },
    // Já aberto em outra tela: a lista atualizada mostra o botão de continuar.
    onError: () => queryClient.invalidateQueries({ queryKey: ["cash-sessions"] }),
  });

  return (
    <div className="open-cash">
      {notice !== null && (
        <p className="notice" role="status">
          {notice}
        </p>
      )}
      {closed !== null && <ClosingSummary session={closed} />}

      <form
        onSubmit={(event) => {
          event.preventDefault();
          open.mutate();
        }}
      >
        <h1>Abrir caixa</h1>
        <p className="muted">Conte o dinheiro que já está na gaveta para dar troco.</p>
        <label>
          Número do caixa
          <input
            type="number"
            min={1}
            max={999}
            required
            value={register}
            onChange={(event) => setRegister(event.target.value)}
          />
        </label>
        <label>
          Fundo de troco
          <MoneyInput cents={openingCents} onCents={setOpeningCents} />
        </label>
        <ErrorMessage error={open.error} />
        <button type="submit" className="primary" disabled={open.isPending}>
          {open.isPending ? "Abrindo…" : "Abrir caixa"}
        </button>
      </form>

      {openSessions.length > 0 && (
        <section>
          <h2>Já abertos</h2>
          <ul className="rows">
            {openSessions.map((session) => (
              <li key={session.id}>
                <span>
                  Caixa {session.register_number}
                  <small>
                    Aberto às {formatTime(session.opened_at)}
                    {session.opened_by_name && ` por ${session.opened_by_name}`}
                  </small>
                </span>
                <button type="button" onClick={() => onChoose(session.register_number)}>
                  Continuar neste
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

function ClosingSummary({ session }: { session: CashSession }) {
  const difference = session.difference_cents ?? 0;
  return (
    <section className="notice" role="status">
      <strong>Caixa {session.register_number} fechado. </strong>
      {difference === 0
        ? "O dinheiro contado bateu com o esperado."
        : `${difference < 0 ? "Faltaram" : "Sobraram"} ${formatMoney(Math.abs(difference))} na gaveta.`}
    </section>
  );
}
