import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it } from "vitest";
import { user } from "../test-data";
import { list, refuse, renderApp } from "../test-server";

it("cadastra um operador", async () => {
  let sent: unknown;
  renderApp("/equipe", {
    "GET /users": () => list(user()),
    "POST /users": ({ body }) => {
      sent = body;
      return { status: 201, body: user({ id: 2 }) };
    },
  });
  const events = userEvent.setup();

  await events.click(await screen.findByRole("button", { name: "Nova pessoa" }));
  await events.type(screen.getByLabelText("Nome"), "Ana");
  await events.type(screen.getByLabelText(/^Usuário/), "Ana");
  await events.type(screen.getByLabelText(/^Senha/), "senha-da-ana{Enter}");

  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  expect(sent).toEqual({
    request_id: expect.any(String),
    name: "Ana",
    username: "ana",
    role: "CASHIER",
    password: "senha-da-ana",
  });
});

it("tira o acesso sem mexer na senha, e mostra a recusa da API", async () => {
  let sent: unknown;
  renderApp("/equipe", {
    "GET /users": () => list(user({ version: 4 })),
    "PUT /users/1": ({ body }) => {
      sent = body;
      return refuse("LAST_MANAGER");
    },
  });
  const events = userEvent.setup();

  await events.click(await screen.findByRole("button", { name: "Editar Carla" }));
  await events.click(screen.getByLabelText("Pode entrar no PDV"));
  await events.click(screen.getByRole("button", { name: "Salvar" }));

  expect((await screen.findByRole("alert")).textContent).toBe("LAST_MANAGER");
  expect(sent).toMatchObject({ active: false, expected_version: 4, new_password: null });
});
