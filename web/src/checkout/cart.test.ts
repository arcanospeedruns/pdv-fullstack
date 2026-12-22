import { describe, expect, it } from "vitest";
import { product } from "../test-data";
import {
  addProduct,
  cartTotal,
  isCart,
  MAX_QUANTITY,
  newCart,
  setQuantity,
  updatePrices,
} from "./cart";

const coffee = product({ id: 1, name: "Café", price_cents: 650 });
const juice = product({ id: 2, name: "Suco", price_cents: 1_210 });

describe("carrinho", () => {
  it("soma o produto repetido na mesma linha", () => {
    const cart = [coffee, juice, coffee].reduce(addProduct, newCart());

    expect(cart.items.map((item) => [item.productId, item.quantity])).toEqual([
      [1, 2],
      [2, 1],
    ]);
    expect(cartTotal(cart)).toBe(2_510);
  });

  it("tira o item quando a quantidade chega a zero e respeita o máximo", () => {
    const cart = addProduct(newCart(), coffee);

    expect(setQuantity(cart, 1, 0).items).toEqual([]);
    expect(setQuantity(cart, 1, 5_000).items[0]?.quantity).toBe(MAX_QUANTITY);
  });

  it("atualiza preços sem mexer nas quantidades nem no requestId", () => {
    const cart = [coffee, coffee, juice].reduce(addProduct, newCart());

    const updated = updatePrices(cart, [{ ...coffee, price_cents: 700 }]);

    expect(cartTotal(updated)).toBe(2 * 700 + 1_210);
    expect(updated.requestId).toBe(cart.requestId);
  });

  it("recusa um carrinho guardado que não serve", () => {
    expect(isCart(addProduct(newCart(), coffee))).toBe(true);
    expect(isCart({ requestId: "x", items: [{ productId: 1 }] })).toBe(false);
    expect(isCart({ requestId: "x", items: [null] })).toBe(false);
    expect(isCart(null)).toBe(false);
  });
});
