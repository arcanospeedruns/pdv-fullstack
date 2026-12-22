import { expect, it } from "vitest";
import { remainingCents, suggestedNotes } from "../checkout/payment";
import { formatDay, formatMoney, shiftDay } from "./format";

it("mostra centavos como reais", () => {
  expect(formatMoney(123_456)).toBe("R$\u00a01.234,56");
});

it("muda de dia atravessando mês, ano e fevereiro bissexto", () => {
  expect(shiftDay("2027-01-01", -1)).toBe("2026-12-31");
  expect(shiftDay("2028-02-28", 1)).toBe("2028-02-29");
});

it("mostra o próprio dia, em qualquer fuso", () => {
  expect(formatDay("2026-12-22")).toBe("terça-feira, 22 de dezembro");
});

it("calcula o que falta e sugere só notas que dão troco", () => {
  expect(remainingCents(3_700, [{ method: "SIMULATED_CARD", amount_cents: 1_000 }])).toBe(2_700);
  expect(suggestedNotes(2_700)).toEqual([5_000, 10_000, 20_000]);
  expect(suggestedNotes(5_000)).toEqual([10_000, 20_000]);
});
