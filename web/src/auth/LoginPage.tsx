import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ReceiptText } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router";
import { api, unwrap } from "../api/client";
import { changeCurrentUser, setupQuery } from "../api/queries";
import { ErrorMessage, LoadError } from "../components/ErrorMessage";
import { USERNAME_PATTERN } from "../team/username";

/** Login ou, com o banco ainda sem ninguém, a criação do primeiro gerente. */
export function LoginPage() {
  const setup = useQuery(setupQuery);

  return (
    <main className="login">
      <div className="card">
        <span className="brand">
          <ReceiptText aria-hidden="true" /> PDV
        </span>
        {setup.data !== undefined ? (
          setup.data.needs_setup ? (
            <SetupForm />
          ) : (
            <LoginForm />
          )
        ) : setup.isError ? (
          <LoadError onRetry={() => setup.refetch()} />
        ) : (
          <p className="empty">Carregando…</p>
        )}
      </div>
    </main>
  );
}

function useLogin() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  return useMutation({
    mutationFn: (body: { username: string; password: string }) =>
      unwrap(api.POST("/auth/login", { body })),
    onSuccess: (user) => {
      changeCurrentUser(queryClient, user);
      // O operador só tem o caixa. O gerente continua na página em que estava.
      if (user.role === "CASHIER") navigate("/", { replace: true });
    },
  });
}

function LoginForm() {
  const login = useLogin();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        login.mutate({ username, password });
      }}
    >
      <h1>Entrar</h1>
      <label>
        Usuário
        <input
          required
          maxLength={32}
          autoComplete="username"
          autoCapitalize="none"
          spellCheck={false}
          // biome-ignore lint/a11y/noAutofocus: a página só tem este formulário.
          autoFocus
          value={username}
          onChange={(event) => setUsername(event.target.value)}
        />
      </label>
      <label>
        Senha
        <input
          type="password"
          required
          maxLength={128}
          autoComplete="current-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
        />
      </label>
      <ErrorMessage error={login.error} messages={{}} />
      <button type="submit" className="primary large" disabled={login.isPending}>
        {login.isPending ? "Entrando…" : "Entrar"}
      </button>
    </form>
  );
}

function SetupForm() {
  const queryClient = useQueryClient();
  const login = useLogin();
  const [requestId, setRequestId] = useState(() => crypto.randomUUID());
  const [name, setName] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");

  const create = useMutation({
    mutationFn: () =>
      unwrap(
        api.POST("/auth/setup", { body: { request_id: requestId, name, username, password } }),
      ),
    // Criar não faz login, e a senha ainda está aqui no formulário.
    onSuccess: () => login.mutate({ username, password }),
    // Alguém criou antes: a página troca sozinha para o login.
    onError: () => queryClient.invalidateQueries(setupQuery),
  });
  const isPending = create.isPending || login.isPending;

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        create.mutate();
      }}
    >
      <div>
        <h1>Criar o gerente</h1>
        <p className="muted">
          Ainda não há ninguém cadastrado. O gerente cadastra depois os operadores de caixa.
        </p>
      </div>
      <label>
        Nome
        <input
          required
          maxLength={80}
          autoComplete="name"
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
      </label>
      <label>
        Usuário
        <input
          required
          minLength={3}
          maxLength={32}
          pattern={USERNAME_PATTERN}
          title="Letras sem acento, números, ponto, hífen e _"
          autoComplete="username"
          autoCapitalize="none"
          spellCheck={false}
          value={username}
          onChange={(event) => setUsername(event.target.value.toLowerCase())}
        />
      </label>
      <label>
        Senha
        <input
          type="password"
          required
          minLength={8}
          maxLength={128}
          autoComplete="new-password"
          value={password}
          onChange={(event) => {
            setPassword(event.target.value);
            // A API não compara a senha entre tentativas: senha nova é outra intenção.
            setRequestId(crypto.randomUUID());
          }}
        />
        <small>Pelo menos 8 caracteres.</small>
      </label>
      <ErrorMessage error={create.error ?? login.error} />
      <button type="submit" className="primary large" disabled={isPending}>
        {isPending ? "Criando…" : "Criar e entrar"}
      </button>
    </form>
  );
}
