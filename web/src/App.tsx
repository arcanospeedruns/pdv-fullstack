import { ChartColumn, Package, ReceiptText, ScanBarcode } from "lucide-react";
import { NavLink, Route, Routes } from "react-router";
import { CheckoutPage } from "./checkout/CheckoutPage";
import { ProductsPage } from "./products/ProductsPage";
import { ReportPage } from "./report/ReportPage";

export function App() {
  return (
    <>
      <nav className="side" aria-label="Principal">
        <span className="brand">
          <ReceiptText aria-hidden="true" /> PDV
        </span>
        <NavLink to="/" end>
          <ScanBarcode aria-hidden="true" /> Caixa
        </NavLink>
        <NavLink to="/produtos">
          <Package aria-hidden="true" /> Produtos
        </NavLink>
        <NavLink to="/relatorio">
          <ChartColumn aria-hidden="true" /> Relatório
        </NavLink>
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
