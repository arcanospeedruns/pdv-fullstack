import { formatMoney } from "../lib/format";
import { fillHours, type Hour, scaleTop } from "./hours";

/**
 * O desenho estica com o cartão, e os textos são HTML por cima, para não esticarem junto.
 * Cada hora é uma coluna: o ponto fica no meio dela, e passar o mouse mostra o valor.
 */
export function HourChart({ hours }: { hours: Hour[] }) {
  const filled = fillHours(hours);
  const top = scaleTop(Math.max(...filled.map((item) => item.total_cents)));
  const share = (item: Hour) => (item.total_cents / top) * 100;
  const points = filled.map(
    (item, index) => `${((index + 0.5) / filled.length) * 100},${100 - share(item)}`,
  );
  const start = 50 / filled.length;

  return (
    <div className="hour-chart">
      <div className="scale" aria-hidden="true">
        {[top, top / 2, 0].map((cents) => (
          <span key={cents}>{formatMoney(cents)}</span>
        ))}
      </div>
      <div className="plot">
        <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
          <path className="grid" d="M0 0H100M0 50H100M0 100H100" />
          <polygon points={`${start},100 ${points.join(" ")} ${100 - start},100`} />
          <polyline points={points.join(" ")} />
        </svg>
        <ul>
          {filled.map((item) => (
            <li key={item.hour}>
              <span className="dot" style={{ bottom: `${share(item)}%` }} aria-hidden="true" />
              <span className="tip" style={{ bottom: `${share(item)}%` }}>
                <strong>{formatMoney(item.total_cents)}</strong>
                {item.sales_count === 1 ? "1 venda" : `${item.sales_count} vendas`}
              </span>
              <span className="hour">{item.hour}h</span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
