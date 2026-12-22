import type { CashSession, Product, User } from "./api/client";

export const product = (changes: Partial<Product> = {}): Product => ({
  id: 1,
  code: "CAFE",
  name: "Café",
  price_cents: 650,
  active: true,
  stock_quantity: 10,
  version: 1,
  created_at: "2026-12-22T12:00:00Z",
  updated_at: "2026-12-22T12:00:00Z",
  ...changes,
});

export const user = (changes: Partial<User> = {}): User => ({
  id: 1,
  username: "carla",
  name: "Carla",
  role: "MANAGER",
  active: true,
  version: 1,
  created_at: "2026-12-22T12:00:00Z",
  ...changes,
});

export const cashSession = (changes: Partial<CashSession> = {}): CashSession => ({
  id: 7,
  register_number: 1,
  opening_cents: 10_000,
  sales_count: 0,
  cash_sales_cents: 0,
  simulated_card_sales_cents: 0,
  simulated_pix_sales_cents: 0,
  expected_cents: 10_000,
  counted_cents: null,
  difference_cents: null,
  version: 1,
  opened_at: "2026-12-22T12:00:00Z",
  closed_at: null,
  ...changes,
});
