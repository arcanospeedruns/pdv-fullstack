import { act, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { cashSession, product } from "../test-data";
import { type Handlers, list, refuse, renderApp } from "../test-server";

const coffee = product({ id: 1, code: "CAFE", name: "Café", price_cents: 650 });
const juice = product({ id: 2, code: "789", name: "Suco", price_cents: 1_200 });
const soldOut = product({ id: 3, code: "BOLO", name: "Bolo", stock_quantity: 0 });

const sale = {
  id: 31,
  cash_session_id: 7,
  total_cents: 650,
  change_cents: 1_350,
  items: [],
  payments: [{ method: "CASH", amount_cents: 2_000 }],
  created_at: "2026-12-22T12:00:00Z",
};

const receipt = {
  sale_id: 31,
  text: "RECIBO SIMULADO\nVenda 31",
  created_at: "2026-12-22T12:00:01Z",
};
const receiptNotReady = { status: 404, body: { code: "RECEIPT_NOT_FOUND", message: "" } };

const base: Handlers = {
  "GET /cash-sessions": () => list(cashSession()),
  "GET /receipts-api/receipts/31": () => ({ body: receipt }),
  "GET /products": ({ url }) => {
    const search = url.searchParams.get("search")?.toUpperCase() ?? "";
    return list(
      ...[coffee, juice, soldOut].filter(
        (item) => item.name.toUpperCase().includes(search) || item.code === search,
      ),
    );
  },
};

beforeEach(() => localStorage.setItem("pdv.register", "1"));
afterEach(() => vi.useRealTimers());

/** Digita como um leitor: sem esperar a resposta de um código para mandar o outro. */
async function scan(user: ReturnType<typeof userEvent.setup>, ...codes: string[]) {
  await screen.findByRole("button", { name: /^Café/ });
  for (const code of codes) await user.keyboard(`${code}{Enter}`);
}

it("vende: leitor, dinheiro e troco", async () => {
  const sent: Record<string, unknown>[] = [];
  renderApp("/", {
    ...base,
    "POST /sales": ({ body }) => {
      sent.push(body);
      return { status: 201, body: sale };
    },
  });
  const user = userEvent.setup();

  await scan(user, "CAFE");
  await screen.findByLabelText("Quantidade de Café");
  await user.keyboard("{F2}");
  expect(document.activeElement).toBe(screen.getByLabelText("Valor entregue"));
  await user.click(screen.getByRole("button", { name: /20,00/ }));
  expect(screen.getByText(/Troco: R\$\s13,50/)).toBeTruthy();
  await user.click(screen.getByRole("button", { name: "Finalizar venda" }));

  await screen.findByRole("heading", { name: "Venda 31 finalizada" });
  expect(document.activeElement?.textContent).toBe("Próxima venda");
  expect(sent).toEqual([
    {
      request_id: expect.any(String),
      cash_session_id: 7,
      expected_total_cents: 650,
      items: [{ product_id: 1, quantity: 1 }],
      payments: [{ method: "CASH", amount_cents: 2_000 }],
    },
  ]);
  expect(screen.queryByLabelText("Quantidade de Café")).toBeNull();
});

it("lê dois códigos seguidos e funciona com o foco em outro botão", async () => {
  renderApp("/", base);
  const user = userEvent.setup();

  await scan(user, "CAFE", "789");
  await user.click(await screen.findByRole("button", { name: "Mais um Café" }));
  await scan(user, "789");

  await waitFor(() => expect(screen.getByLabelText("Quantidade de Suco").textContent).toBe("2"));
  expect(screen.getByLabelText("Quantidade de Café").textContent).toBe("2");
});

it("não adiciona produto sem estoque", async () => {
  renderApp("/", base);

  await scan(userEvent.setup(), "BOLO");

  expect(await screen.findByText("Bolo está sem estoque.")).toBeTruthy();
  expect(screen.queryByLabelText("Quantidade de Bolo")).toBeNull();
});

it("repete com o mesmo request_id quando a resposta se perde", async () => {
  const ids: unknown[] = [];
  renderApp("/", {
    ...base,
    "POST /sales": ({ body }) => {
      ids.push(body.request_id);
      return ids.length === 1 ? "sem resposta" : { status: 201, body: sale };
    },
  });
  const user = userEvent.setup();

  await scan(user, "CAFE");
  await screen.findByLabelText("Quantidade de Café");
  await user.keyboard("{F2}{Enter}");

  await screen.findByRole("heading", { name: "Venda 31 finalizada" }, { timeout: 3_000 });
  expect(ids).toHaveLength(2);
  expect(ids[0]).toBe(ids[1]);
});

it("divide o pagamento e não deixa o cartão passar do que falta", async () => {
  let payments: unknown;
  renderApp("/", {
    ...base,
    "POST /sales": ({ body }) => {
      payments = body.payments;
      return { status: 201, body: sale };
    },
  });
  const user = userEvent.setup();
  await scan(user, "789");
  await screen.findByLabelText("Quantidade de Suco");
  await user.keyboard("{F2}");
  await user.click(screen.getByLabelText("Cartão (simulado)"));
  const amount = screen.getByLabelText("Valor");

  await user.clear(amount);
  await user.type(amount, "1201");
  expect(screen.getByRole("button", { name: "Finalizar venda" })).toHaveProperty("disabled", true);

  await user.clear(amount);
  await user.type(amount, "500{Enter}");
  await user.click(screen.getByLabelText("Pix (simulado)"));
  await user.click(screen.getByRole("button", { name: "Finalizar venda" }));

  await screen.findByRole("heading", { name: "Venda 31 finalizada" });
  expect(payments).toEqual([
    { method: "SIMULATED_CARD", amount_cents: 500 },
    { method: "SIMULATED_PIX", amount_cents: 700 },
  ]);
});

it("busca o preço novo quando a API recusa o total", async () => {
  renderApp("/", {
    ...base,
    "POST /sales": () => refuse("SALE_TOTAL_CHANGED"),
    "GET /products/1": () => ({ body: { ...coffee, price_cents: 700 } }),
  });
  const user = userEvent.setup();

  await scan(user, "CAFE");
  await screen.findByLabelText("Quantidade de Café");
  await user.keyboard("{F2}{Enter}");

  expect(await screen.findByText(/O total foi atualizado/)).toBeTruthy();
  expect(screen.getByText(/R\$\s7,00 cada/)).toBeTruthy();
  expect(screen.queryByRole("dialog")).toBeNull();
});

it("avisa quando a tentativa anterior já tinha sido gravada", async () => {
  renderApp("/", { ...base, "POST /sales": () => refuse("REQUEST_ID_REUSED") });
  const user = userEvent.setup();

  await scan(user, "CAFE");
  await screen.findByLabelText("Quantidade de Café");
  await user.keyboard("{F2}{Enter}");

  expect(await screen.findByText(/A primeira tentativa desta venda foi gravada/)).toBeTruthy();
});

it("fecha o caixa com a versão do resumo que está na tela", async () => {
  let isOpen = true;
  let sent: Record<string, unknown> = {};
  renderApp("/", {
    ...base,
    "GET /cash-sessions": () => (isOpen ? list(cashSession({ version: 4 })) : list()),
    "POST /cash-sessions/7/close": ({ body }) => {
      sent = body;
      isOpen = false;
      return { body: cashSession({ counted_cents: 9_800, difference_cents: -200 }) };
    },
  });
  const user = userEvent.setup();

  await user.click(await screen.findByRole("button", { name: "Fechar caixa" }));
  await user.type(screen.getByLabelText("Dinheiro contado na gaveta"), "9800{Enter}");

  expect(await screen.findByText(/Faltaram R\$\s2,00 na gaveta/)).toBeTruthy();
  expect(sent).toMatchObject({ expected_version: 4, counted_cents: 9_800 });
});

it("espera o recibo, que chega depois da venda", async () => {
  let asked = 0;
  renderApp("/", {
    ...base,
    "POST /sales": () => ({ status: 201, body: sale }),
    "GET /receipts-api/receipts/31": () => {
      asked += 1;
      return asked === 1 ? receiptNotReady : { body: receipt };
    },
  });
  const user = userEvent.setup();

  await scan(user, "CAFE");
  await screen.findByLabelText("Quantidade de Café");
  await user.keyboard("{F2}{Enter}");

  expect(await screen.findByText("Gerando o recibo…")).toBeTruthy();
  expect(await screen.findByText(/RECIBO SIMULADO/, {}, { timeout: 3_000 })).toBeTruthy();
  // O recibo chegou sem tirar o foco do botão: Enter continua indo para a próxima venda.
  expect(document.activeElement?.textContent).toBe("Próxima venda");
});

it("com o serviço de recibos fora do ar, a venda segue e dá para buscar depois", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  let isDown = true;
  renderApp("/", {
    ...base,
    "POST /sales": () => ({ status: 201, body: sale }),
    "GET /receipts-api/receipts/31": () => (isDown ? "sem resposta" : { body: receipt }),
  });
  const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });

  await scan(user, "CAFE");
  await screen.findByLabelText("Quantidade de Café");
  await user.keyboard("{F2}{Enter}");
  await screen.findByText("Gerando o recibo…");
  await act(() => vi.advanceTimersByTimeAsync(15_000));

  expect(screen.getByText(/A venda está gravada, mas o recibo/)).toBeTruthy();
  isDown = false;
  await user.click(screen.getByRole("button", { name: "Buscar de novo" }));
  expect(await screen.findByText(/RECIBO SIMULADO/)).toBeTruthy();
});
