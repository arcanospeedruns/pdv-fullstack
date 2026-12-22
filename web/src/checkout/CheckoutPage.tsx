import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { ApiError, api, type CashSession, type Sale, unwrap } from "../api/client";
import { LoadError } from "../components/ErrorMessage";
import { formatTime } from "../lib/format";
import { CartPanel } from "./CartPanel";
import { CloseCashDialog } from "./CloseCashDialog";
import { addProduct, cartTotal, newCart, setQuantity, updatePrices } from "./cart";
import { OpenCash } from "./OpenCash";
import { PaymentDialog } from "./PaymentDialog";
import { ProductSearch } from "./ProductSearch";
import { SaleDoneDialog } from "./SaleDoneDialog";
import { useCart } from "./useCart";
import { useCashSession } from "./useCashSession";

export function CheckoutPage() {
  const queryClient = useQueryClient();
  const { query, openSessions, current, chooseRegister } = useCashSession();
  const [cart, setCart] = useCart();
  const [dialog, setDialog] = useState<"payment" | "close-cash" | null>(null);
  const [doneSale, setDoneSale] = useState<Sale | null>(null);
  const [closed, setClosed] = useState<CashSession | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const canPay = current !== null && cart.items.length > 0 && dialog === null && doneSale === null;

  useEffect(() => {
    if (!canPay) return;
    const openWithF2 = (event: KeyboardEvent) => {
      if (event.key !== "F2") return;
      event.preventDefault();
      setDialog("payment");
    };
    window.addEventListener("keydown", openWithF2);
    return () => window.removeEventListener("keydown", openWithF2);
  }, [canPay]);

  function handleSold(sale: Sale) {
    setDialog(null);
    setNotice(null);
    setDoneSale(sale);
    setCart(newCart());
    // Estoque, resumo do caixa e relatório mudaram.
    queryClient.invalidateQueries();
  }

  /** Erros que mudam a tela inteira. Os outros aparecem dentro da janela de pagamento. */
  async function handleSaleError(error: Error) {
    if (!(error instanceof ApiError)) return;
    if (error.code === "SALE_TOTAL_CHANGED") {
      setDialog(null);
      setNotice("Um preço mudou no cadastro. Conferindo os valores.");
      try {
        const products = await Promise.all(
          cart.items.map((item) =>
            unwrap(
              api.GET("/products/{product_id}", {
                params: { path: { product_id: item.productId } },
              }),
            ),
          ),
        );
        setCart((latest) => updatePrices(latest, products));
        setNotice("Um preço mudou no cadastro. O total foi atualizado: confira com o cliente.");
      } catch {
        setNotice(
          "Um preço mudou no cadastro, e não deu para buscar o novo. Tente receber de novo.",
        );
      }
      queryClient.invalidateQueries({ queryKey: ["products"] });
    }
    if (error.code === "CASH_SESSION_CLOSED") {
      setDialog(null);
      setNotice("Este caixa foi fechado em outra tela. Os itens continuam no carrinho.");
      queryClient.invalidateQueries({ queryKey: ["cash-sessions"] });
    }
    if (error.code === "REQUEST_ID_REUSED") {
      setDialog(null);
      setNotice(
        "A primeira tentativa desta venda foi gravada, com os itens de antes. Peça ao gerente para conferir no relatório antes de cobrar de novo.",
      );
      setCart((latest) => ({ ...latest, requestId: crypto.randomUUID() }));
      queryClient.invalidateQueries();
    }
  }

  if (query.isPending) return <p className="empty">Carregando…</p>;
  if (query.data === undefined) return <LoadError onRetry={() => query.refetch()} />;

  if (current === null) {
    return (
      <OpenCash
        openSessions={openSessions}
        closed={closed}
        notice={notice}
        onChoose={(register) => {
          setClosed(null);
          setNotice(null);
          chooseRegister(register);
        }}
      />
    );
  }

  return (
    <div className="checkout">
      <section className="checkout-main">
        <header className="page-header">
          <div>
            <h1>Caixa {current.register_number}</h1>
            <p className="muted">
              Aberto às {formatTime(current.opened_at)}
              {current.opened_by_name && ` por ${current.opened_by_name}`}
            </p>
          </div>
          <button type="button" onClick={() => setDialog("close-cash")}>
            Fechar caixa
          </button>
        </header>
        <ProductSearch onAdd={(product) => setCart((latest) => addProduct(latest, product))} />
      </section>

      <CartPanel
        cart={cart}
        notice={notice}
        onQuantity={(id, quantity) => setCart((latest) => setQuantity(latest, id, quantity))}
        onClear={() => setCart(newCart())}
        onPay={() => setDialog("payment")}
      />

      {dialog === "payment" && (
        <PaymentDialog
          cart={cart}
          totalCents={cartTotal(cart)}
          cashSessionId={current.id}
          onSold={handleSold}
          onError={handleSaleError}
          onClose={() => setDialog(null)}
        />
      )}
      {dialog === "close-cash" && (
        <CloseCashDialog
          session={current}
          onClosed={(session) => {
            setDialog(null);
            setClosed(session);
            queryClient.invalidateQueries({ queryKey: ["cash-sessions"] });
          }}
          onClose={() => setDialog(null)}
        />
      )}
      {doneSale !== null && <SaleDoneDialog sale={doneSale} onClose={() => setDoneSale(null)} />}
    </div>
  );
}
