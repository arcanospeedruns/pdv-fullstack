import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import type { User } from "../api/client";
import { usersQuery } from "../api/queries";
import { LoadError } from "../components/ErrorMessage";
import { ROLE_LABELS } from "../lib/format";
import { UserDialog } from "./UserDialog";

export function TeamPage() {
  const users = useQuery(usersQuery);
  /** A pessoa em edição, ou "new" para cadastrar. */
  const [editing, setEditing] = useState<User | "new" | null>(null);

  return (
    <div className="page">
      <header className="page-header">
        <div>
          <h1>Equipe</h1>
          <p className="muted">O operador abre o caixa, vende e fecha. O gerente faz tudo.</p>
        </div>
        <button type="button" className="primary" onClick={() => setEditing("new")}>
          Nova pessoa
        </button>
      </header>

      {users.data === undefined ? (
        users.isError ? (
          <LoadError onRetry={() => users.refetch()} />
        ) : (
          <p className="empty">Carregando…</p>
        )
      ) : (
        <ul className="rows team card">
          {users.data.items.map((user) => (
            <li key={user.id}>
              <span className="name">
                {user.name}
                {!user.active && <span className="tag">Sem acesso</span>}
                <small>{user.username}</small>
              </span>
              <span className="muted">{ROLE_LABELS[user.role]}</span>
              <button
                type="button"
                aria-label={`Editar ${user.name}`}
                onClick={() => setEditing(user)}
              >
                Editar
              </button>
            </li>
          ))}
        </ul>
      )}

      {editing !== null && (
        <UserDialog
          user={editing === "new" ? null : editing}
          onSaved={() => setEditing(null)}
          onClose={() => setEditing(null)}
        />
      )}
    </div>
  );
}
