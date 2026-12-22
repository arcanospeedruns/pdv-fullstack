import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, type User, type UserRole, unwrap } from "../api/client";
import { currentUserQuery, usersQuery } from "../api/queries";
import { Dialog } from "../components/Dialog";
import { ErrorMessage } from "../components/ErrorMessage";
import { ROLE_LABELS } from "../lib/format";
import { USERNAME_PATTERN } from "./username";

const ROLES: UserRole[] = ["CASHIER", "MANAGER"];

type Props = {
  /** Nulo para cadastrar. */
  user: User | null;
  onSaved: () => void;
  onClose: () => void;
};

export function UserDialog({ user, onSaved, onClose }: Props) {
  const queryClient = useQueryClient();
  const [requestId, setRequestId] = useState(() => crypto.randomUUID());
  const [name, setName] = useState(user?.name ?? "");
  const [username, setUsername] = useState("");
  const [role, setRole] = useState<UserRole>(user?.role ?? "CASHIER");
  const [active, setActive] = useState(user?.active ?? true);
  const [password, setPassword] = useState("");

  const save = useMutation({
    mutationFn: () => {
      const fields = { request_id: requestId, name, role };
      if (user === null)
        return unwrap(api.POST("/users", { body: { ...fields, username, password } }));
      return unwrap(
        api.PUT("/users/{user_id}", {
          params: { path: { user_id: user.id } },
          body: {
            ...fields,
            active,
            expected_version: user.version,
            new_password: password === "" ? null : password,
          },
        }),
      );
    },
    onSuccess: onSaved,
    onSettled: () => {
      queryClient.invalidateQueries(usersQuery);
      // Pode ter sido a própria pessoa: muda o nome no menu, ou pede login se trocou a senha.
      queryClient.invalidateQueries(currentUserQuery);
    },
  });

  return (
    <Dialog title={user === null ? "Nova pessoa" : `Editar ${user.name}`} onClose={onClose}>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate();
        }}
      >
        <label>
          Nome
          <input
            required
            maxLength={80}
            autoComplete="off"
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        </label>
        {user === null && (
          <label>
            Usuário
            <input
              required
              minLength={3}
              maxLength={32}
              pattern={USERNAME_PATTERN}
              title="Letras sem acento, números, ponto, hífen e _"
              autoComplete="off"
              autoCapitalize="none"
              spellCheck={false}
              value={username}
              onChange={(event) => setUsername(event.target.value.toLowerCase())}
            />
            <small>Para entrar no PDV. Não dá para mudar depois.</small>
          </label>
        )}
        <fieldset className="methods">
          <legend>Perfil</legend>
          {ROLES.map((option) => (
            <label key={option}>
              <input
                type="radio"
                name="role"
                checked={role === option}
                onChange={() => setRole(option)}
              />
              {ROLE_LABELS[option]}
            </label>
          ))}
        </fieldset>
        <label>
          {user === null ? "Senha" : "Senha nova"}
          <input
            type="password"
            required={user === null}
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
          <small>
            {user === null
              ? "Pelo menos 8 caracteres."
              : "Deixe em branco para manter a atual. Trocar tira a pessoa de onde ela estiver logada."}
          </small>
        </label>
        {user !== null && (
          <label className="check">
            <input
              type="checkbox"
              checked={active}
              onChange={(event) => setActive(event.target.checked)}
            />
            Pode entrar no PDV
          </label>
        )}
        <ErrorMessage error={save.error} />
        <button type="submit" className="primary large" disabled={save.isPending}>
          {save.isPending ? "Salvando…" : "Salvar"}
        </button>
      </form>
    </Dialog>
  );
}
