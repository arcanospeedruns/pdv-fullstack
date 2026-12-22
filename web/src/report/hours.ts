import type { DailyReport } from "../api/client";

export type Hour = DailyReport["hours"][number];

// Mesmo com uma venda só, o gráfico mostra pelo menos o horário comercial.
const OPENING = 8;
const CLOSING = 18;

/** A API manda só as horas com venda. Aqui entram as vazias, com zero, para a linha cair nelas. */
export function fillHours(hours: Hour[]): Hour[] {
  const byHour = new Map(hours.map((item) => [item.hour, item]));
  const first = Math.min(OPENING, ...byHour.keys());
  const last = Math.max(CLOSING, ...byHour.keys());
  return Array.from(
    { length: last - first + 1 },
    (_, index) =>
      byHour.get(first + index) ?? { hour: first + index, sales_count: 0, total_cents: 0 },
  );
}

/** Topo da escala: o primeiro valor redondo (1, 2, 2,5 ou 5 seguido de zeros) que cabe tudo. */
export function scaleTop(largestCents: number): number {
  const power = 10 ** Math.floor(Math.log10(Math.max(largestCents, 100)));
  return [1, 2, 2.5, 5, 10].map((step) => step * power).find((top) => top >= largestCents) ?? 0;
}
