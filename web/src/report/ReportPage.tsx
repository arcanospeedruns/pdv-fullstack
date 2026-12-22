import { useQuery } from "@tanstack/react-query";
import { Banknote, ReceiptText, ShoppingCart } from "lucide-react";
import type { ReactNode } from "react";
import { useSearchParams } from "react-router";
import { dailyReportQuery } from "../api/queries";
import { LoadError } from "../components/ErrorMessage";
import { formatDay, formatMoney, PAYMENT_LABELS, shiftDay } from "../lib/format";
import { HourChart } from "./HourChart";

const DATE = /^\d{4}-\d{2}-\d{2}$/;

export function ReportPage() {
  // O dia fica no endereço: dá para recarregar, voltar e mandar o link.
  const [params, setParams] = useSearchParams();
  const param = params.get("dia");
  const date = param !== null && DATE.test(param) ? param : null;
  const report = useQuery(dailyReportQuery(date));
  const goTo = (day: string | null) => setParams(day === null ? {} : { dia: day });

  if (report.data === undefined) {
    return report.isError ? (
      <LoadError onRetry={() => report.refetch()} />
    ) : (
      <p className="empty">Carregando…</p>
    );
  }

  const { data } = report;
  const payments = [
    { label: PAYMENT_LABELS.CASH, cents: data.cash_sales_cents },
    { label: PAYMENT_LABELS.SIMULATED_CARD, cents: data.simulated_card_sales_cents },
    { label: PAYMENT_LABELS.SIMULATED_PIX, cents: data.simulated_pix_sales_cents },
  ];

  return (
    <div className="page">
      <header className="page-header">
        <div>
          <h1>Relatório do dia</h1>
          <p className="muted">{formatDay(data.date)}, todos os caixas</p>
        </div>
        <div className="day-picker">
          <button
            type="button"
            aria-label="Dia anterior"
            onClick={() => goTo(shiftDay(data.date, -1))}
          >
            ‹
          </button>
          <input
            type="date"
            aria-label="Dia"
            min="2000-01-01"
            max="2099-12-31"
            required
            value={date ?? data.date}
            onChange={(event) => event.target.validity.valid && goTo(event.target.value)}
          />
          <button
            type="button"
            aria-label="Próximo dia"
            disabled={date === null}
            onClick={() => goTo(shiftDay(data.date, 1))}
          >
            ›
          </button>
          <button type="button" disabled={date === null} onClick={() => goTo(null)}>
            Hoje
          </button>
        </div>
      </header>

      <dl className="figures">
        <Figure icon={<Banknote />} label="Total vendido" value={formatMoney(data.total_cents)} />
        <Figure icon={<ShoppingCart />} label="Vendas" value={data.sales_count} />
        <Figure
          icon={<ReceiptText />}
          label="Média por venda"
          value={
            data.sales_count === 0
              ? "–"
              : formatMoney(Math.round(data.total_cents / data.sales_count))
          }
        />
      </dl>

      {data.sales_count === 0 ? (
        <p className="empty card">Nenhuma venda neste dia.</p>
      ) : (
        <div className="report-grid">
          <section className="card chart-card">
            <h2>Vendas por hora</h2>
            <HourChart hours={data.hours} />
          </section>
          <section className="card">
            <h2>Formas de pagamento</h2>
            <Bars rows={payments} />
            <p className="muted">Cartão e Pix são simulados: nada foi cobrado de verdade.</p>
          </section>
          <section className="card top-products">
            <h2>Mais vendidos</h2>
            <Bars
              rows={data.top_products.map((product) => ({
                label: product.product_name,
                detail: `${product.quantity} un.`,
                cents: product.total_cents,
              }))}
            />
          </section>
        </div>
      )}
    </div>
  );
}

function Figure(props: { icon: ReactNode; label: string; value: ReactNode }) {
  return (
    <div className="card">
      <span className="figure-icon" aria-hidden="true">
        {props.icon}
      </span>
      <dt>{props.label}</dt>
      <dd>{props.value}</dd>
    </div>
  );
}

/** Barras com o valor escrito ao lado: a maior ocupa a largura toda. */
function Bars({ rows }: { rows: { label: string; detail?: string; cents: number }[] }) {
  const largest = Math.max(1, ...rows.map((row) => row.cents));
  return (
    <ul className="bars">
      {rows.map((row, index) => (
        // biome-ignore lint/suspicious/noArrayIndexKey: nomes podem se repetir, e a lista vem pronta.
        <li key={index}>
          <span className="name">
            {row.label}
            {row.detail !== undefined && <small>{row.detail}</small>}
          </span>
          <strong>{formatMoney(row.cents)}</strong>
          <span className="track" aria-hidden="true">
            <span style={{ width: `${(row.cents / largest) * 100}%` }} />
          </span>
        </li>
      ))}
    </ul>
  );
}
