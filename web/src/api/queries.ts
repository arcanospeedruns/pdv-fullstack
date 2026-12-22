import { keepPreviousData, QueryClient, queryOptions } from "@tanstack/react-query";
import { ApiError, api, receiptsApi, unwrap } from "./client";

const retryUncertain = (failures: number, error: Error) =>
  failures < 2 && error instanceof ApiError && error.isUncertain;

export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: { retry: retryUncertain, networkMode: "always" },
      // Escrita também repete sozinha, porque leva sempre o mesmo request_id.
      // "always": sem rede, falha e avisa, em vez de ficar esperando a conexão voltar.
      mutations: { retry: retryUncertain, networkMode: "always" },
    },
  });
}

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
