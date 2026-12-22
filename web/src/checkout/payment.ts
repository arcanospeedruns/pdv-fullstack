import type { Payment } from "../api/client";

const NOTES_CENTS = [500, 1_000, 2_000, 5_000, 10_000, 20_000];

export const paidTotal = (payments: Payment[]) =>
  payments.reduce((sum, payment) => sum + payment.amount_cents, 0);

/** Quanto ainda falta. Negativo é troco. */
export const remainingCents = (totalCents: number, payments: Payment[]) =>
  totalCents - paidTotal(payments);

/** Notas que pagam o que falta e dão troco, da menor para a maior. */
export const suggestedNotes = (missingCents: number) =>
  NOTES_CENTS.filter((note) => note > missingCents).slice(0, 3);
