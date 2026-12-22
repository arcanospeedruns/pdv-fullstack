/** Lê um valor guardado no navegador. Se não existir ou não servir, devolve null. */
export function readStored<T>(
  storage: Storage,
  key: string,
  isValid: (value: unknown) => value is T,
): T | null {
  try {
    const value: unknown = JSON.parse(storage.getItem(key) ?? "null");
    return isValid(value) ? value : null;
  } catch {
    return null;
  }
}
