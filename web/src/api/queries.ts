import {
  keepPreviousData,
  MutationCache,
  QueryCache,
  QueryClient,
  queryOptions,
} from "@tanstack/react-query";
import { ApiError, api, receiptsApi, type User, unwrap } from "./client";

const retryUncertain = (failures: number, error: Error) =>
  failures < 2 && error instanceof ApiError && error.isUncertain;

export function createQueryClient(): QueryClient {
  // Vale para qualquer chamada: a sessão pode acabar, ou o perfil mudar, no meio do uso.
  const onError = (error: Error) => {
    if (!(error instanceof ApiError)) return;
    if (error.code === "NOT_AUTHENTICATED") client.setQueryData(currentUserQuery.queryKey, null);
    if (error.code === "PERMISSION_DENIED") client.invalidateQueries(currentUserQuery);
  };
  const client = new QueryClient({
    queryCache: new QueryCache({ onError }),
    mutationCache: new MutationCache({ onError }),
    defaultOptions: {
      queries: { retry: retryUncertain, networkMode: "always" },
      // Escrita também repete sozinha, porque leva sempre o mesmo request_id.
      // "always": sem rede, falha e avisa, em vez de ficar esperando a conexão voltar.
      mutations: { retry: retryUncertain, networkMode: "always" },
    },
  });
  return client;
}

/** Quem está logado, ou null. O cookie é HttpOnly: a tela não o vê, então pergunta à API. */
export const currentUserQuery = queryOptions({
  queryKey: ["current-user"],
  queryFn: async (): Promise<User | null> => {
    try {
      return await unwrap(api.GET("/auth/me"));
    } catch (error) {
      if (error instanceof ApiError && error.code === "NOT_AUTHENTICATED") return null;
      throw error;
    }
  },
});

/** Troca quem está logado e esquece os dados que a outra pessoa carregou. */
export function changeCurrentUser(client: QueryClient, user: User | null) {
  client.removeQueries({ predicate: (query) => query.queryKey[0] !== "current-user" });
  client.setQueryData(currentUserQuery.queryKey, user);
}

export const setupQuery = queryOptions({
  queryKey: ["setup"],
  queryFn: () => unwrap(api.GET("/auth/setup")),
});

export const usersQuery = queryOptions({
  queryKey: ["users"],
  queryFn: () => unwrap(api.GET("/users", { params: { query: { limit: 100 } } })),
});

export const productsQuery = (query: {
  search: string;
  include_inactive?: boolean;
  limit: number;
  offset?: number;
}) =>
  queryOptions({
    queryKey: ["products", query],
    queryFn: () => unwrap(api.GET("/products", { params: { query } })),
    placeholderData: keepPreviousData,
  });

export const stockMovementsQuery = (productId: number) =>
  queryOptions({
    queryKey: ["stock-movements", productId],
    queryFn: () =>
      unwrap(
        api.GET("/products/{product_id}/stock-movements", {
          params: { path: { product_id: productId }, query: { limit: 8 } },
        }),
      ),
  });

export const openCashSessionsQuery = queryOptions({
  queryKey: ["cash-sessions", "open"],
  queryFn: () =>
    unwrap(api.GET("/cash-sessions", { params: { query: { open_only: true, limit: 100 } } })),
});

/** O recibo chega pela fila, pouco depois da venda: pergunta de novo por uns 10 segundos. */
export const receiptQuery = (saleId: number) =>
  queryOptions({
    queryKey: ["receipt", saleId],
    queryFn: () =>
      unwrap(receiptsApi.GET("/receipts/{sale_id}", { params: { path: { sale_id: saleId } } })),
    retry: 10,
    retryDelay: 1_000,
    // Recibo gravado não muda.
    staleTime: Number.POSITIVE_INFINITY,
  });

/** Sem data, a API responde com o dia de hoje no fuso da loja. */
export const dailyReportQuery = (date: string | null) =>
  queryOptions({
    queryKey: ["daily-report", date],
    queryFn: () =>
      unwrap(api.GET("/reports/daily", { params: { query: date === null ? {} : { date } } })),
    placeholderData: keepPreviousData,
  });
