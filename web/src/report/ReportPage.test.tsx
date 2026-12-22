import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it } from "vitest";
import { renderApp } from "../test-server";

it("começa no dia de hoje da loja e anda para o dia anterior", async () => {
  const asked: (string | null)[] = [];
  renderApp("/relatorio", {
    "GET /reports/daily": ({ url }) => {
      const date = url.searchParams.get("date");
      asked.push(date);
      const count = date === null ? 4 : 0;
      return {
        body: {
          date: date ?? "2026-12-22",
          sales_count: count,
          total_cents: count * 2_500,
          cash_sales_cents: count * 2_500,
          simulated_card_sales_cents: 0,
          simulated_pix_sales_cents: 0,
          hours: count === 0 ? [] : [{ hour: 14, sales_count: 4, total_cents: 10_000 }],
          top_products: [],
        },
      };
    },
  });

  expect(await screen.findByText(/terça-feira, 22 de dezembro/)).toBeTruthy();
  expect(screen.getByText(/25,00/)).toBeTruthy();
  await userEvent.setup().click(screen.getByRole("button", { name: "Dia anterior" }));

  expect(await screen.findByText("Nenhuma venda neste dia.")).toBeTruthy();
  expect(asked).toEqual([null, "2026-12-21"]);
});
