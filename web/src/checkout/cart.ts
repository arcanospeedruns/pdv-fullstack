import type { Product } from "../api/client";

export type CartItem = {
  productId: number;
  name: string;
  unitPriceCents: number;
  quantity: number;
};

/** O requestId nasce com o carrinho e vai em toda tentativa de gravar esta venda. */
export type Cart = { requestId: string; items: CartItem[] };

// Os mesmos limites do contrato da API.
export const MAX_QUANTITY = 1_000;
export const MAX_ITEMS = 100;

export const newCart = (): Cart => ({ requestId: crypto.randomUUID(), items: [] });

export const cartTotal = (cart: Cart) =>
  cart.items.reduce((sum, item) => sum + item.unitPriceCents * item.quantity, 0);

/** Produto repetido soma na linha que já existe: a API recusa o mesmo produto em duas linhas. */
export function addProduct(cart: Cart, product: Product): Cart {
  const current = cart.items.find((item) => item.productId === product.id);
  if (current !== undefined) return setQuantity(cart, product.id, current.quantity + 1);
  if (cart.items.length >= MAX_ITEMS) return cart;
  const item: CartItem = {
    productId: product.id,
    name: product.name,
    unitPriceCents: product.price_cents,
    quantity: 1,
  };
  return { ...cart, items: [...cart.items, item] };
}

/** Quantidade zero tira o item. */
export function setQuantity(cart: Cart, productId: number, quantity: number): Cart {
  const items = cart.items
    .map((item) =>
      item.productId === productId ? { ...item, quantity: Math.min(quantity, MAX_QUANTITY) } : item,
    )
    .filter((item) => item.quantity > 0);
  return { ...cart, items };
}

export function updatePrices(cart: Cart, products: Product[]): Cart {
  const byId = new Map(products.map((product) => [product.id, product]));
  const items = cart.items.map((item) => {
    const product = byId.get(item.productId);
    return product === undefined
      ? item
      : { ...item, name: product.name, unitPriceCents: product.price_cents };
  });
  return { ...cart, items };
}

export function isCart(value: unknown): value is Cart {
  if (typeof value !== "object" || value === null) return false;
  const { requestId, items } = value as Partial<Cart>;
  return (
    typeof requestId === "string" &&
    Array.isArray(items) &&
    items.every(
      (item) =>
        Number.isInteger(item?.productId) &&
        typeof item.name === "string" &&
        Number.isInteger(item.unitPriceCents) &&
        Number.isInteger(item.quantity),
    )
  );
}
