import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it } from "vitest";
import { cashSession, product, user } from "../test-data";
import { type Handlers, list, refuse, renderApp } from "../test-server";

const cashier = user({ id: 2, username: "ana", name: "Ana", role: "CASHIER" });
const notAuthenticated = () => refuse("NOT_AUTHENTICATED", 401);

const loggedOut: Handlers = {
  "GET /auth/me": notAuthenticated,
  "GET /auth/setup": () => ({ body: { needs_setup: false } }),
  "GET /cash-sessions": () => list(),
};

async function fillLogin(name: string, password: string) {
  const events = userEvent.setup();
  await events.type(await screen.findByLabelText("Usuário"), name);
  await events.type(screen.getByLabelText("Senha"), `${password}{Enter}`);
}

it("operador entra e só vê o caixa", async () => {
  let sent: unknown;
  renderApp("/relatorio", {
    ...loggedOut,
    "POST /auth/login": ({ body }) => {
      sent = body;
      return { body: cashier };
    },
  });

  await fillLogin("ana", "senha-da-ana");

  expect(await screen.findByRole("heading", { name: "Abrir caixa" })).toBeTruthy();
  expect(sent).toEqual({ username: "ana", password: "senha-da-ana" });
  expect(screen.getByText("Operador de caixa")).toBeTruthy();
  expect(screen.getAllByRole("link").map((link) => link.textContent?.trim())).toEqual(["Caixa"]);
});

it("mostra o erro do login e continua no formulário", async () => {
  renderApp("/", {
    ...loggedOut,
    "POST /auth/login": () => ({
      status: 401,
      body: { code: "INVALID_CREDENTIALS", message: "Usuário ou senha incorretos." },
    }),
  });

  await fillLogin("ana", "errada");

  expect((await screen.findByRole("alert")).textContent).toBe("Usuário ou senha incorretos.");
  expect(screen.getByLabelText("Usuário")).toHaveProperty("value", "ana");
});

it("sem ninguém cadastrado, cria o gerente e entra", async () => {
  let created: unknown;
  let logged: unknown;
  renderApp("/", {
    ...loggedOut,
    "GET /auth/setup": () => ({ body: { needs_setup: true } }),
    "POST /auth/setup": ({ body }) => {
      created = body;
      return { status: 201, body: user() };
    },
    "POST /auth/login": ({ body }) => {
      logged = body;
      return { body: user() };
    },
  });
  const events = userEvent.setup();

  await events.type(await screen.findByLabelText("Nome"), "Carla");
  await events.type(screen.getByLabelText("Usuário"), "Carla");
  await events.type(screen.getByLabelText(/^Senha/), "senha-da-carla{Enter}");

  expect(await screen.findByRole("link", { name: "Equipe" })).toBeTruthy();
  const fields = { username: "carla", password: "senha-da-carla" };
  expect(created).toEqual({ request_id: expect.any(String), name: "Carla", ...fields });
  expect(logged).toEqual(fields);
});

it("operador não abre a página do gerente pelo endereço", async () => {
  renderApp("/relatorio", { "GET /auth/me": () => ({ body: cashier }) });

  expect(await screen.findByText("Esta página é só para o gerente.")).toBeTruthy();
});

it("sessão vencida no meio da venda pede login e devolve o mesmo carrinho", async () => {
  localStorage.setItem("pdv.register", "1");
  let isExpired = false;
  const ids: unknown[] = [];
  renderApp("/", {
    "GET /auth/me": () => (isExpired ? notAuthenticated() : { body: cashier }),
    "GET /auth/setup": () => ({ body: { needs_setup: false } }),
    "GET /cash-sessions": () => list(cashSession()),
    "GET /products": () => list(product()),
    "POST /sales": ({ body }) => {
      ids.push(body.request_id);
      isExpired = ids.length === 1;
      return isExpired ? notAuthenticated() : refuse("INSUFFICIENT_STOCK");
    },
    "POST /auth/login": () => {
      isExpired = false;
      return { body: cashier };
    },
  });
  const events = userEvent.setup();
  await events.click(await screen.findByRole("button", { name: /^Café/ }));
  await events.keyboard("{F2}{Enter}");

  await fillLogin("ana", "senha-da-ana");
  await screen.findByLabelText("Quantidade de Café");
  await events.keyboard("{F2}{Enter}");

  await waitFor(() => expect(ids).toHaveLength(2));
  expect(ids[0]).toBe(ids[1]);
});

it("sair esvazia o carrinho e volta para o login", async () => {
  localStorage.setItem("pdv.register", "1");
  renderApp("/", {
    "GET /auth/setup": () => ({ body: { needs_setup: false } }),
    "GET /cash-sessions": () => list(cashSession()),
    "GET /products": () => list(product()),
    "POST /auth/logout": () => ({ body: { status: "ok" } }),
  });
  const events = userEvent.setup();
  await events.click(await screen.findByRole("button", { name: /^Café/ }));
  await screen.findByLabelText("Quantidade de Café");

  await events.click(screen.getByRole("button", { name: "Sair" }));

  expect(await screen.findByRole("heading", { name: "Entrar" })).toBeTruthy();
  expect(sessionStorage.getItem("pdv.cart")).toBeNull();
});
