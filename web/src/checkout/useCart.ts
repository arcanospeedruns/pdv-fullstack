import { useEffect, useState } from "react";
import { readStored } from "../lib/storage";
import { type Cart, isCart, newCart } from "./cart";

const KEY = "pdv.cart";

/**
 * O carrinho fica no sessionStorage: sobrevive a um F5 e à troca de tela, e cada aba tem o seu.
 * O requestId vai junto, então recarregar no meio de um envio também não duplica a venda.
 */
export function useCart() {
  const [cart, setCart] = useState<Cart>(
    () => readStored(sessionStorage, KEY, isCart) ?? newCart(),
  );
  useEffect(() => sessionStorage.setItem(KEY, JSON.stringify(cart)), [cart]);
  return [cart, setCart] as const;
}

export function forgetCart() {
  sessionStorage.removeItem(KEY);
}
