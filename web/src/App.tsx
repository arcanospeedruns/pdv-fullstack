import { NavLink, Route, Routes } from "react-router";
import { CheckoutPage } from "./checkout/CheckoutPage";
import { ProductsPage } from "./products/ProductsPage";
import { ReportPage } from "./report/ReportPage";

export function App() {
  return (
    <>
      <nav className="side" aria-label="Principal">
        <span className="brand">
          <img src="/favicon.svg" alt="" width="28" height="28" />
          PDV
        </span>
        <NavLink to="/" end>
          Caixa
        </NavLink>
        <NavLink to="/produtos">Produtos</NavLink>
        <NavLink to="/relatorio">Relatório</NavLink>
      </nav>
      <main>
        <Routes>
          <Route path="/" element={<CheckoutPage />} />
          <Route path="/produtos" element={<ProductsPage />} />
          <Route path="/relatorio" element={<ReportPage />} />
          <Route path="*" element={<p className="empty">Esta página não existe.</p>} />
        </Routes>
      </main>
    </>
  );
}
