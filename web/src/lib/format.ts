import type { PaymentMethod, UserRole } from "../api/client";

const money = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });
const time = new Intl.DateTimeFormat("pt-BR", { hour: "2-digit", minute: "2-digit" });
const dateTime = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "short" });
// Um dia sem hora ("2026-12-22") é lido pelo JavaScript como meia-noite em UTC. Mostrar em outro
// fuso daria o dia anterior no Brasil.
const day = new Intl.DateTimeFormat("pt-BR", {
  weekday: "long",
  day: "numeric",
  month: "long",
  timeZone: "UTC",
});

/** Só aqui os centavos viram reais, e só para mostrar. */
export const formatMoney = (cents: number) => money.format(cents / 100);
export const formatTime = (iso: string) => time.format(new Date(iso));
export const formatDateTime = (iso: string) => dateTime.format(new Date(iso));
export const formatDay = (date: string) => day.format(new Date(date));

export function shiftDay(date: string, days: number): string {
  const shifted = new Date(date);
  shifted.setUTCDate(shifted.getUTCDate() + days);
  return shifted.toISOString().slice(0, 10);
}

export const ROLE_LABELS: Record<UserRole, string> = {
  CASHIER: "Operador de caixa",
  MANAGER: "Gerente",
};

export const PAYMENT_LABELS: Record<PaymentMethod, string> = {
  CASH: "Dinheiro",
  SIMULATED_CARD: "Cartão (simulado)",
  SIMULATED_PIX: "Pix (simulado)",
};
