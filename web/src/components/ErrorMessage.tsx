import { ApiError, type ErrorCode } from "../api/client";

/** Só os casos em que a tela sabe dizer mais do que a mensagem da API. */
const MESSAGES: Partial<Record<ErrorCode, string>> = {
  NO_RESPONSE:
    "Sem resposta do servidor. Pode tentar de novo: se já tiver sido gravado, não duplica.",
  DATABASE_UNAVAILABLE:
    "O banco de dados não respondeu. Pode tentar de novo: se já tiver sido gravado, não duplica.",
  VERSION_CONFLICT:
    "Os dados mudaram depois que você abriu esta janela. Volte, confira e tente de novo.",
  REQUEST_ID_REUSED:
    "A tentativa anterior foi gravada, com os dados de antes. Volte e confira antes de repetir.",
};

type Props = { error: Error | null; messages?: Partial<Record<ErrorCode, string>> };

export function ErrorMessage({ error, messages = MESSAGES }: Props) {
  if (error === null) return null;
  const known = error instanceof ApiError ? (messages[error.code] ?? error.message) : null;
  return (
    <p className="error" role="alert">
      {known ?? "Algo deu errado. Tente de novo."}
    </p>
  );
}

/** Falha ao carregar uma lista: aqui nada foi gravado, só falta tentar de novo. */
export function LoadError({ onRetry }: { onRetry: () => void }) {
  return (
    <div className="empty" role="alert">
      <p>Não deu para carregar.</p>
      <button type="button" onClick={onRetry}>
        Tentar de novo
      </button>
    </div>
  );
}
