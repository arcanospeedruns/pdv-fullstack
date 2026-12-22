import { QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { vi } from "vitest";
import { App } from "./App";
import { createQueryClient } from "./api/queries";

type Call = { url: URL; body: Record<string, unknown> };
type Reply = { status?: number; body: unknown } | "sem resposta";
export type Handlers = Record<string, (call: Call) => Reply>;

/** Troca só a rede: a tela, o cliente HTTP e as repetições são os de verdade. */
export function renderApp(path: string, handlers: Handlers) {
  vi.stubGlobal("fetch", async (request: Request) => {
    const url = new URL(request.url);
    const route = `${request.method} ${url.pathname.replace("/api", "")}`;
    const handler = handlers[route];
    if (handler === undefined) throw new Error(`rota não prevista no teste: ${route}`);
    const text = await request.text();
    const reply = handler({ url, body: text === "" ? {} : JSON.parse(text) });
    if (reply === "sem resposta") throw new TypeError("Failed to fetch");
    return Response.json(reply.body, { status: reply.status ?? 200 });
  });
  render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

export const list = (...items: unknown[]) => ({ body: { items, total: items.length } });
export const refuse = (code: string) => ({ status: 409, body: { code, message: code } });
