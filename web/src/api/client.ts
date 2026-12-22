import createClient from "openapi-fetch";
import type { components as ReceiptComponents, paths as ReceiptPaths } from "./receipts-schema";
import type { components, paths } from "./schema";

type Schemas = components["schemas"];
export type Product = Schemas["ProductResponse"];
export type CashSession = Schemas["CashSessionResponse"];
export type Sale = Schemas["SaleResponse"];
export type DailyReport = Schemas["DailyReportResponse"];
export type User = Schemas["UserResponse"];
export type UserRole = Schemas["UserRole"];
export type PaymentMethod = Schemas["PaymentMethod"];
export type Payment = Schemas["PaymentRequest"];

/** Os códigos dos dois serviços, mais um da tela: a resposta não chegou, não se sabe se gravou. */
export type ErrorCode =
  Schemas["ErrorCode"] | ReceiptComponents["schemas"]["ErrorCode"] | "NO_RESPONSE";

export class ApiError extends Error {
  readonly code: ErrorCode;

  constructor(code: ErrorCode, message: string) {
    super(message);
    this.code = code;
  }

  /** A escrita pode ter sido gravada. Repetir com o mesmo `request_id` é seguro. */
  get isUncertain(): boolean {
    return this.code === "NO_RESPONSE" || this.code === "DATABASE_UNAVAILABLE";
  }
}

const TIMEOUT_MS = 10_000;

const options = (path: string) => ({
  baseUrl: new URL(path, window.location.origin).href,
  fetch: (request: Request) => fetch(request, { signal: AbortSignal.timeout(TIMEOUT_MS) }),
});

export const api = createClient<paths>(options("/api"));
export const receiptsApi = createClient<ReceiptPaths>(options("/receipts-api"));

/** Espera a chamada e devolve só os dados. Qualquer falha vira ApiError. */
export async function unwrap<T>(
  call: Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T> {
  let result: { data?: T; error?: unknown };
  try {
    result = await call;
  } catch {
    throw noResponse();
  }
  if (result.data !== undefined) return result.data;
  if (isErrorBody(result.error)) throw new ApiError(result.error.code, result.error.message);
  // Um 502 do nginx, por exemplo, vem em HTML.
  throw noResponse();
}

function noResponse(): ApiError {
  return new ApiError("NO_RESPONSE", "Sem resposta do servidor. Tente de novo.");
}

function isErrorBody(body: unknown): body is Schemas["ErrorResponse"] {
  return typeof body === "object" && body !== null && "code" in body && "message" in body;
}
