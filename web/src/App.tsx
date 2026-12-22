import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChartColumn, LogOut, Package, ReceiptText, ScanBarcode, Users } from "lucide-react";
import type { ReactNode } from "react";
import { NavLink, Route, Routes } from "react-router";
import { api, type User, unwrap } from "./api/client";
import { changeCurrentUser, currentUserQuery } from "./api/queries";
import { LoginPage } from "./auth/LoginPage";
import { CheckoutPage } from "./checkout/CheckoutPage";
import { forgetCart } from "./checkout/useCart";
import { ErrorMessage, LoadError } from "./components/ErrorMessage";
import { ROLE_LABELS } from "./lib/format";
import { ProductsPage } from "./products/ProductsPage";
import { ReportPage } from "./report/ReportPage";
import { TeamPage } from "./team/TeamPage";

export function App() {
  const user = useQuery(currentUserQuery);

  if (user.data === undefined) {
    return (
      <main>
        {user.isError ? (
          <LoadError onRetry={() => user.refetch()} />
        ) : (
          <p className="empty">Carregando…</p>
        )}
      </main>
    );
  }
  if (user.data === null) return <LoginPage />;

  // Esconder é só conforto. Quem barra o operador é a API.
  const isManager = user.data.role === "MANAGER";
  const forManager = (page: ReactNode) =>
    isManager ? page : <p className="empty">Esta página é só para o gerente.</p>;

  return (
    <>
      <nav className="side" aria-label="Principal">
        <span className="brand">
          <ReceiptText aria-hidden="true" /> PDV
        </span>
        <NavLink to="/" end>
          <ScanBarcode aria-hidden="true" /> Caixa
        </NavLink>
        {isManager && (
          <>
            <NavLink to="/produtos">
              <Package aria-hidden="true" /> Produtos
            </NavLink>
            <NavLink to="/relatorio">
              <ChartColumn aria-hidden="true" /> Relatório
            </NavLink>
            <NavLink to="/equipe">
              <Users aria-hidden="true" /> Equipe
            </NavLink>
          </>
        )}
        <Account user={user.data} />
      </nav>
      <main>
        <Routes>
          <Route path="/" element={<CheckoutPage />} />
          <Route path="/produtos" element={forManager(<ProductsPage />)} />
          <Route path="/relatorio" element={forManager(<ReportPage />)} />
          <Route path="/equipe" element={forManager(<TeamPage />)} />
          <Route path="*" element={<p className="empty">Esta página não existe.</p>} />
        </Routes>
      </main>
    </>
  );
}

function Account({ user }: { user: User }) {
  const queryClient = useQueryClient();
  const logout = useMutation({
    mutationFn: () => unwrap(api.POST("/auth/logout")),
    onSuccess: () => {
      // Quem sai de propósito não deixa a venda pela metade para a próxima pessoa.
      forgetCart();
      changeCurrentUser(queryClient, null);
    },
  });

  return (
    <div className="account">
      <span className="name">
        {user.name}
        <small>{ROLE_LABELS[user.role]}</small>
      </span>
      <button type="button" disabled={logout.isPending} onClick={() => logout.mutate()}>
        <LogOut aria-hidden="true" /> Sair
      </button>
      <ErrorMessage error={logout.error} messages={{}} />
    </div>
  );
}
