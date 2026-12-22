import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it } from "vitest";
import { product } from "../test-data";
import { list, refuse, renderApp } from "../test-server";

it("cadastra com o preço em centavos e já abre a entrada de estoque", async () => {
  let sent: unknown;
  renderApp("/produtos", {
    "GET /products": () => list(),
    "POST /products": ({ body }) => {
      sent = body;
      return { status: 201, body: product({ stock_quantity: 0 }) };
    },
    "GET /products/1/stock-movements": () => list(),
  });
  const user = userEvent.setup();

  await user.click(await screen.findByRole("button", { name: "Novo produto" }));
  await user.type(screen.getByLabelText("Nome"), "Café");
  await user.type(screen.getByLabelText(/^Código/), "cafe");
  await user.type(screen.getByLabelText("Preço"), "1250");
  await user.click(screen.getByRole("button", { name: "Salvar" }));

  expect(await screen.findByRole("button", { name: "Dar entrada" })).toBeTruthy();
  expect(sent).toEqual({
    request_id: expect.any(String),
    code: "CAFE",
    name: "Café",
    price_cents: 1_250,
  });
});

it("edita com a versão lida e avisa se outra pessoa mudou antes", async () => {
  let sent: unknown;
  renderApp("/produtos", {
    "GET /products": () => list(product({ version: 3 })),
    "PUT /products/1": ({ body }) => {
      sent = body;
      return refuse("VERSION_CONFLICT");
    },
  });
  const user = userEvent.setup();

  await user.click(await screen.findByRole("button", { name: "Editar Café" }));
  await user.click(screen.getByLabelText("À venda no caixa"));
  await user.click(screen.getByRole("button", { name: "Salvar" }));

  expect((await screen.findByRole("alert")).textContent).toContain("Os dados mudaram");
  expect(sent).toMatchObject({ expected_version: 3, active: false, price_cents: 650 });
});
