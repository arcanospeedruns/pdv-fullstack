import { expect, it } from "vitest";
import { fillHours, scaleTop } from "./hours";

it("completa as horas sem venda e estica quando há venda fora do horário comercial", () => {
  const filled = fillHours([
    { hour: 10, sales_count: 2, total_cents: 1_950 },
    { hour: 22, sales_count: 1, total_cents: 650 },
  ]);

  expect(filled.map((item) => item.hour)).toEqual([
    8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22,
  ]);
  expect(filled[2]?.total_cents).toBe(1_950);
  expect(filled[3]?.total_cents).toBe(0);
});

it("arredonda o topo da escala para cima", () => {
  expect(scaleTop(1_950)).toBe(2_000);
  expect(scaleTop(2_000)).toBe(2_000);
  expect(scaleTop(25_400)).toBe(50_000);
  expect(scaleTop(1)).toBe(100);
});
